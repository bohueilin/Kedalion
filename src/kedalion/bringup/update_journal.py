"""Reconcile a single-process synthetic ACT update journal with the original generated frames."""

from __future__ import annotations

import argparse
import hashlib
import io
import math
import re
import struct
import sys
from pathlib import Path

from kedalion.bringup.training_view import _open, _read
from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex, strict_json_loads

SCHEMA = "kedalion.optimizer-journal.v1"
IDS = ("episode_index", "frame_index", "index")
ORDER = [
    "preprocessor_returned",
    "update_enter",
    "forward_enter",
    "forward_return",
    "accelerated_step_enter",
    "adamw_step_enter",
    "adamw_step_return",
    "accelerated_step_return",
    "update_return",
]
SKIPPED = [*ORDER[:5], *ORDER[7:]]
WIDTH = 12  # Two SO-101 arms, five arm motors and one gripper each.


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def _natural(value):
    return type(value) is int and value >= 0


def _vector(value, size):
    return isinstance(value, list) and len(value) == size


def validate_context(context):
    """Check the independently supplied scope, update interval and process pins."""
    _require(isinstance(context, dict), "expected context object")
    _require(
        (context.get("kind"), context.get("schema_id"), context.get("scope"))
        == ("start", SCHEMA, "SIMULATION_ONLY"),
        "unknown journal schema or scope",
    )
    for key in ("attempt_sha256", "selected_view_sha256", "original_parquet_sha256"):
        _require(_digest(context.get(key)), f"missing or invalid {key}")
    name = context.get("process_id")
    _require(isinstance(name, str) and name.strip(), "missing process_id")
    for key in ("start_step", "end_step", "batch_size", "chunk_size"):
        _require(_natural(context.get(key)), f"invalid {key}")
    _require(context["end_step"] > context["start_step"], "empty requested update interval")
    _require(context["batch_size"] > 0 and context["chunk_size"] > 0, "empty batch or chunk")
    parent = context.get("parent_checkpoint_sha256")
    _require(
        "parent_checkpoint_sha256" in context
        and (parent is None if context["start_step"] == 0 else _digest(parent)),
        "parent checkpoint disagrees with start_step",
    )
    selected = context.get("selected_episodes")
    _require(
        isinstance(selected, list)
        and len(selected) > 0
        and all(_natural(i) for i in selected)
        and len(set(selected)) == len(selected),
        "invalid selected_episodes",
    )
    if "episode_lengths" in context:
        lengths = context["episode_lengths"]
        _require(
            isinstance(lengths, dict)
            and lengths.keys() == {str(i) for i in selected}
            and all(_natural(n) and n > 0 for n in lengths.values()),
            "episode_lengths must cover the selected episodes",
        )


def _coordinates(value):
    # Raw journal input goes through the finite-number JSON reader. The source can be Arrow.
    return _vector(value, WIDTH) and all(
        type(v) in (int, float) and math.isfinite(v) for v in value
    )


def _source_index(rows, context):
    if rows is None:
        return None
    by_episode = {ep: {} for ep in context["selected_episodes"]}
    seen = set()
    for row in rows:
        _require(isinstance(row, dict), "invalid original source row")
        _require(all(_natural(row.get(k)) for k in IDS), "invalid original source identity")
        ep, frame, index = (row[k] for k in IDS)
        _require(index not in seen, "duplicate global index in original source")
        seen.add(index)
        if ep in by_episode:
            _require(frame not in by_episode[ep], "duplicate original episode and frame")
            _require(
                all(_coordinates(row.get(k)) for k in ("observation.state", "action")),
                "invalid original state or action",
            )
            by_episode[ep][frame] = row
    for ep, frames in by_episode.items():
        _require(
            frames and min(frames) == 0 and max(frames) == len(frames) - 1,
            f"original episode {ep} is absent or has missing frames",
        )
        if "episode_lengths" in context:
            _require(len(frames) == context["episode_lengths"][str(ep)], "episode length mismatch")
    return by_episode


def _rows(witness, context, source):
    batch, chunk = context["batch_size"], context["chunk_size"]
    rows = witness.get("rows")
    _require(_vector(rows, batch), "wrong update batch size")
    result = []
    for row in rows:
        _require(isinstance(row, dict) and all(_natural(row.get(k)) for k in IDS), "invalid row ID")
        ep, frame, _ = (row[k] for k in IDS)
        _require(ep in context["selected_episodes"], "row lies outside selected episodes")
        masks = row.get("action_is_pad")
        targets = row.get("raw_target_sequence")
        _require(
            _vector(masks, chunk) and all(type(p) is bool for p in masks), "invalid target padding"
        )
        _require(
            _coordinates(row.get("raw_observation_state"))
            and _vector(targets, chunk)
            and all(_coordinates(v) for v in targets),
            "invalid raw state or target sequence",
        )
        target_ids = None
        if source is not None:
            frames = source[ep]
            anchor = frames.get(frame)
            _require(
                anchor is not None
                and anchor["index"] == row["index"]
                and anchor["observation.state"] == row["raw_observation_state"],
                "original frame pointer or state disagrees",
            )
            target_ids = []
            for offset, (target, padded) in enumerate(zip(targets, masks, strict=True)):
                wanted = frame + offset
                original = frames[min(wanted, len(frames) - 1)]
                _require(
                    target == original["action"] and padded == (wanted >= len(frames)),
                    "within-episode original target or padding disagrees",
                )
                target_ids.append(original["index"])
        result.append(
            {k: row[k] for k in IDS} | {"action_is_pad": masks, "target_global_ids": target_ids}
        )
    return result


def _tensors(witness, rows, context, events):
    sizes = (context["batch_size"], context["chunk_size"])
    tensors = witness.get("processed_tensors")
    _require(isinstance(tensors, dict), "missing processed tensor receipts")
    for receipt in tensors.values():
        _require(
            isinstance(receipt, dict)
            and _digest(receipt.get("sha256"))
            and isinstance(receipt.get("dtype"), str)
            and isinstance(receipt.get("shape"), list)
            and all(_natural(v) for v in receipt["shape"]),
            "invalid tensor receipt",
        )
    shapes = {
        "action": ("torch.float32", [*sizes, WIDTH]),
        "observation.state": ("torch.float32", [sizes[0], WIDTH]),
        "action_is_pad": ("torch.bool", list(sizes)),
        "episode_index": ("torch.int64", [sizes[0]]),
        "index": ("torch.int64", [sizes[0]]),
    }
    if "frame_index" in tensors:
        shapes["frame_index"] = ("torch.int64", [sizes[0]])
    for key, (dtype, shape) in shapes.items():
        t = tensors.get(key, {})
        _require(t.get("dtype") == dtype and t.get("shape") == shape, f"invalid {key} tensor")

    for key in IDS:
        if key in tensors:
            values = [r[key] for r in rows]
            _require(all(v < 2**63 for v in values), "index outside torch.int64")
            _require(
                sha256_hex(struct.pack(f"<{len(values)}q", *values)) == tensors[key]["sha256"],
                f"{key} tensor differs from ordered raw identities",
            )
    masks = bytes(p for row in rows for p in row["action_is_pad"])
    _require(sha256_hex(masks) == tensors["action_is_pad"]["sha256"], "padding tensor differs")
    if "forward_enter" in events:
        _require(
            witness.get("same_preprocessed_object_at_forward") is True
            and canonical_json_bytes(witness.get("forward_tensors"))
            == canonical_json_bytes(tensors),
            "processed and forward inputs differ",
        )
        visible = witness.get("identity_fields_at_forward")
        _require(isinstance(visible, dict) and visible.keys() == set(IDS), "missing forward IDs")
        for key in IDS:
            expected = [r[key] for r in rows] if key in tensors else None
            _require(
                canonical_json_bytes(visible[key]) == canonical_json_bytes(expected),
                f"forward {key} differs from the observed rows",
            )


def _update(record, context, source):
    w = record.get("witness")
    _require(isinstance(w, dict), "missing update witness")
    for field, key in (
        ("scope", "scope"),
        ("selected_original_episodes", "selected_episodes"),
        ("original_parquet_sha256", "original_parquet_sha256"),
    ):
        if field in w:
            _require(canonical_json_bytes(w[field]) == canonical_json_bytes(context[key]), field)
    events = w.get("events")
    _require(
        isinstance(events, list)
        and events
        and any(events == order[: len(events)] for order in (ORDER, SKIPPED)),
        "invalid nested update event order",
    )
    rows = _rows(w, context, source)
    _tensors(w, rows, context, events)
    if "accelerated_step_return" in events:
        skipped = "adamw_step_return" not in events
        _require(w.get("accelerate_step_was_skipped") is skipped, "inconsistent optimizer skip")
    status = "INTERRUPTED"
    if events == ORDER:
        status = "COMPLETED"
    elif events == SKIPPED:
        status = "SKIPPED"
    return {"step": record["step"], "status": status, "last_event": events[-1], "rows": rows}


def audit_journal(journal: Path, context: dict, source_rows):
    """Read one process segment. Direct callers supply independently authenticated source rows."""
    validate_context(context)
    source = _source_index(source_rows, context)
    start, end = context["start_step"], context["end_step"]
    previous, terminal, torn = start, None, False
    missing, updates = [], []
    digest = hashlib.sha256()
    with _open(journal) as stream:
        first = stream.readline()
        digest.update(first)
        _require(first.endswith(b"\n"), "missing complete journal header")
        _require(
            canonical_json_bytes(strict_json_loads(first)) == canonical_json_bytes(context),
            "journal header differs from independent context",
        )
        for line in stream:
            digest.update(line)
            _require(terminal is None, "record follows terminal receipt")
            if not line.endswith(b"\n"):
                torn = True
                break
            record = strict_json_loads(line)
            _require(isinstance(record, dict), "invalid journal record")
            step = record.get("step")
            _require(_natural(step) and start <= step <= end, "invalid journal step")
            if record.get("kind") == "finish":
                code = record.get("trainer_exit")
                _require(type(code) is int and step >= previous, "invalid terminal receipt")
                terminal = record
            else:
                _require(record.get("kind") == "update" and step > previous, "invalid update order")
                if step > previous + 1:
                    missing.append([previous + 1, step - 1])
                updates.append(_update(record, context, source))
                previous = step
    if previous < end:
        missing.append([previous + 1, end])
    requested = end - start
    completed = sum(r["status"] == "COMPLETED" for r in updates)
    success = terminal is not None and terminal["trainer_exit"] == 0 and terminal["step"] == end
    return {
        "scope": context["scope"],
        "schema_id": "kedalion.optimizer-journal-report.v1",
        "context": context,
        "journal_sha256": digest.hexdigest(),
        "status": "COMPLETE"
        if success and completed == requested and source is not None
        else "INCOMPLETE",
        "requested_updates": requested,
        "observed_updates": len(updates),
        "completed_updates": completed,
        "skipped_updates": sum(r["status"] == "SKIPPED" for r in updates),
        "source_verified_updates": completed if source is not None else 0,
        "source_status": "CALLER_SUPPLIED_ROWS" if source is not None else "UNAVAILABLE",
        "missing_step_ranges": missing,
        "torn_last_line": torn,
        "trainer_exit": None if terminal is None else terminal["trainer_exit"],
        "terminal_step": None if terminal is None else terminal["step"],
        "updates": updates,
    }


def audit_parquet(journal, context, parquet):
    """Authenticate and decode the same bytes. The initial CPU fixture fits in memory."""
    validate_context(context)
    if parquet is None:
        return audit_journal(journal, context, None)
    raw = _read(parquet)
    _require(sha256_hex(raw) == context["original_parquet_sha256"], "original Parquet pin differs")
    try:
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise ValueError("use the locked dataset environment for Parquet replay") from exc
    table = pq.ParquetFile(io.BytesIO(raw))
    columns = [*IDS, "observation.state", "action"]
    rows = (
        r
        for batch in table.iter_batches(columns=columns, use_threads=False)
        for r in batch.to_pylist()
    )
    report = audit_journal(journal, context, rows)
    report["source_status"] = "PINNED_PARQUET"
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal", type=Path, required=True)
    parser.add_argument("--context", type=Path, required=True)
    parser.add_argument("--context-sha256", required=True)
    parser.add_argument("--original-parquet", type=Path)
    args = parser.parse_args(argv)
    try:
        context_bytes = _read(args.context)
        _require(
            sha256_hex(context_bytes) == args.context_sha256, "independent context pin differs"
        )
        report = audit_parquet(
            args.journal, strict_json_loads(context_bytes), args.original_parquet
        )
        print(canonical_json_bytes(report).decode())
        return 0 if report["status"] == "COMPLETE" else 2
    except (ValueError, OSError) as exc:
        print(f"update journal refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
