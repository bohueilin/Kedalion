"""Reconstruct float32 ACT motion tensors at observed CPU forwards from original generated data."""

from __future__ import annotations

import argparse
import io
import math
import sys
from pathlib import Path

import numpy as np

from kedalion.bringup.stage_a_lineage import _document
from kedalion.bringup.training_view import SCHEMA as VIEW_SCHEMA
from kedalion.bringup.training_view import _read
from kedalion.bringup.update_journal import (
    WIDTH,
    _digest,
    _natural,
    _require,
    audit_journal,
    validate_context,
)
from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex, strict_json_loads

FIELDS = ("observation.state", "action")
TYPES = dict(zip(FIELDS, ("STATE", "ACTION"), strict=True))
F32 = np.dtype("<f4")
CONFIG = "pretrained_model/policy_preprocessor.json"


def _decode_original(raw):
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise ValueError(
            "use the locked dataset environment for original Parquet motion replay"
        ) from exc
    file = pq.ParquetFile(io.BytesIO(raw))
    columns = ["index", "episode_index", "frame_index", *FIELDS]
    _require(set(columns).issubset(file.schema_arrow.names), "missing original frame columns")
    for key in FIELDS:
        typ = file.schema_arrow.field(key).type
        _require(
            (
                pa.types.is_list(typ)
                or pa.types.is_fixed_size_list(typ)
                or pa.types.is_large_list(typ)
            )
            and pa.types.is_float32(typ.value_type),
            f"unsupported original {key} dtype, expected a float32 vector",
        )
    return [r for b in file.iter_batches(columns=columns, use_threads=False) for r in b.to_pylist()]


def _processor(config, members):
    steps = config.get("steps")
    _require(
        config.get("name") == "policy_preprocessor"
        and isinstance(steps, list)
        and all(isinstance(s, dict) and isinstance(s.get("config"), dict) for s in steps)
        and [s.get("registry_name") for s in steps]
        == [
            "rename_observations_processor",
            "to_batch_processor",
            "device_processor",
            "normalizer_processor",
        ],
        "unsupported processor pipeline",
    )
    rename, batch, device, norm = (s["config"] for s in steps)
    keys = norm.get("normalize_observation_keys")
    _require(
        keys is None or (isinstance(keys, list) and "observation.state" in keys),
        "processor excludes normalization of the observed state",
    )
    _require(
        rename == {"rename_map": {}}
        and batch == {}
        and device == {"device": "cpu", "float_dtype": None},
        "unsupported renaming, batching or CPU dtype conversion",
    )
    for field, kind in TYPES.items():
        features = norm.get("features")
        modes = norm.get("norm_map")
        _require(
            isinstance(features, dict)
            and canonical_json_bytes(features.get(field))
            == canonical_json_bytes({"type": kind, "shape": [WIDTH]})
            and isinstance(modes, dict)
            and modes.get(kind) == "MEAN_STD",
            f"unsupported {field} feature or normalization mode",
        )
    eps = norm.get("eps")
    _require(
        type(eps) in (int, float) and 0 < eps <= float(np.finfo(np.float32).max),
        "invalid processor eps",
    )
    e = np.float32(eps)
    _require(e > 0, "processor eps underflows float32")
    filename = steps[-1].get("state_file")
    _require(
        isinstance(filename, str)
        and Path(filename).name == filename
        and filename.endswith(".safetensors")
        and _digest(members.get("pretrained_model/" + filename)),
        "missing named normalizer state-file digest",
    )
    return e, {
        "filename": filename,
        "sha256": members["pretrained_model/" + filename],
        "read_status": "DIGEST_ONLY",
    }


def _scale(stats, eps):
    params = {}
    for field in FIELDS:
        values = stats.get(field)
        _require(isinstance(values, dict), f"missing selected stats for {field}")
        converted = {}
        for name in ("mean", "std"):
            v = values.get(name)
            _require(
                isinstance(v, list)
                and len(v) == WIDTH
                and all(
                    type(n) in (int, float) and abs(n) <= float(np.finfo(np.float32).max) for n in v
                ),
                f"invalid finite float32 {field} {name}",
            )
            converted[name] = np.asarray(v, dtype=F32)
        _require(all(n >= 0 for n in values["std"]), f"negative {field} standard deviation")
        with np.errstate(over="ignore"):
            denom = np.add(converted["std"], eps, dtype=F32)
        _require(np.isfinite(denom).all() and (denom > 0).all(), "invalid float32 denominator")
        params[field] = converted["mean"], denom
    return params


def _expected(rows, originals, scale):
    arrays = {
        "observation.state": [originals[r["index"]]["observation.state"] for r in rows],
        "action": [[originals[i]["action"] for i in r["target_global_ids"]] for r in rows],
    }
    out = {}
    for key, values in arrays.items():
        mean, denom = scale[key]
        with np.errstate(over="ignore", invalid="ignore"):
            tensor = np.asarray(values, dtype=F32)
            centered = np.subtract(tensor, mean, dtype=F32)
            normalized = np.divide(centered, denom, dtype=F32)
        _require(np.isfinite(normalized).all(), f"nonfinite reconstructed {key}")
        out[key] = sha256_hex(normalized.tobytes(order="C")), list(normalized.shape)
    return out


def audit_motion(
    segment_dir,
    context_sha256,
    journal_sha256,
    inventory_sha256,
    checkpoint_step,
    original_parquet,
    selected_stats,
    processor_config,
):
    """Use independently pinned small single-shard archive receipts; emit a read-only report."""
    ctx = _document(segment_dir / "expected-context.json", context_sha256)
    validate_context(ctx)
    _require(
        _natural(checkpoint_step) and ctx["start_step"] < checkpoint_step <= ctx["end_step"],
        "checkpoint lies outside this process interval",
    )
    inventory = _document(segment_dir / "checkpoints.json", inventory_sha256)
    names = [
        name
        for name in inventory
        if name.isascii() and name.isdigit() and int(name) == checkpoint_step
    ]
    _require(
        len(names) == 1 and isinstance(inventory[names[0]], dict),
        "missing or ambiguous numeric checkpoint",
    )
    members = inventory[names[0]]
    config = _document(processor_config, members.get(CONFIG))
    eps, saved = _processor(config, members)
    view = _document(segment_dir / "selected-view.json", ctx["selected_view_sha256"])
    _require(
        view.get("schema_id") == VIEW_SCHEMA
        and canonical_json_bytes(view.get("selected_episode_ids"))
        == canonical_json_bytes(ctx["selected_episodes"])
        and isinstance(view.get("source_files"), dict)
        and [
            v
            for k, v in view["source_files"].items()
            if k.startswith("data/") and k.endswith(".parquet")
        ]
        == [ctx["original_parquet_sha256"]],
        "selected view does not bind the original shard and ordered episode selection",
    )
    stats = _document(selected_stats, view.get("stats_sha256"))
    scale = _scale(stats, eps)
    raw = _read(original_parquet)
    _require(sha256_hex(raw) == ctx["original_parquet_sha256"], "original Parquet pin differs")
    originals = _decode_original(raw)
    path = segment_dir / "journal.jsonl"
    journal = audit_journal(path, ctx, originals)
    _require(journal["journal_sha256"] == journal_sha256, "journal pin differs")
    by_index = {r["index"]: r for r in originals}
    coverage = {u["step"]: u for u in journal["updates"]}
    _require(
        max(coverage, default=ctx["start_step"]) <= checkpoint_step,
        "journal extends beyond numeric checkpoint",
    )
    # Reopen only the exact journal bytes independently verified above; the source arrays
    # for the numerical calculation come from the original shard, not from this document.
    raw_journal = _read(path)
    _require(sha256_hex(raw_journal) == journal_sha256, "journal changed during motion replay")
    forwards = []
    counts = {k: {"scalars_compared": 0, "matched_forwards": 0} for k in FIELDS}
    matched_forwards = matched_completed = 0
    for line in raw_journal.split(b"\n")[:-1]:
        row = strict_json_loads(line)
        if row["kind"] != "update" or "forward_enter" not in row["witness"]["events"]:
            continue
        u = coverage[row["step"]]
        expected = _expected(u["rows"], by_index, scale)
        motion = {}
        for key, (digest, shape) in expected.items():
            obs = row["witness"]["forward_tensors"][key]
            equal = (
                obs["shape"] == shape
                and obs["dtype"] == "torch.float32"
                and obs["sha256"] == digest
            )
            motion[key] = {
                "shape": shape,
                "dtype": "float32-le",
                "matches": equal,
                "observed_sha256": obs["sha256"],
                "reconstructed_sha256": digest,
            }
            counts[key]["scalars_compared"] += math.prod(shape)
            counts[key]["matched_forwards"] += int(equal)
        match = all(v["matches"] for v in motion.values())
        matched_forwards += int(match)
        matched_completed += int(match and u["status"] == "COMPLETED")
        forwards.append(
            {
                "step": row["step"],
                "update_status": u["status"],
                "rows": len(u["rows"]),
                "padded_targets": sum(sum(r["action_is_pad"]) for r in u["rows"]),
                "motion": motion,
            }
        )
    status = "NO_OBSERVED_FORWARD"
    if forwards:
        status = (
            "MATCHED_OBSERVED_FORWARD" if matched_forwards == len(forwards) else "MOTION_DIFFERS"
        )
    return {
        "schema_id": "kedalion.optimizer-motion-report.v1",
        "scope": ctx["scope"],
        "process_id": ctx["process_id"],
        "attempt_sha256": ctx["attempt_sha256"],
        "context_sha256": context_sha256,
        "journal_sha256": journal_sha256,
        "journal_status": journal["status"],
        "requested_updates": journal["requested_updates"],
        "source_verified_updates": journal["source_verified_updates"],
        "checkpoint_step": checkpoint_step,
        "inventory_sha256": inventory_sha256,
        "original_parquet_sha256": ctx["original_parquet_sha256"],
        "selected_view_sha256": ctx["selected_view_sha256"],
        "selected_stats_sha256": view["stats_sha256"],
        "processor_config_sha256": members[CONFIG],
        "saved_normalizer_state": saved,
        "image_observations": "UNVERIFIED",
        "normalization_status": status,
        "compared_forwards": len(forwards),
        "matched_forwards": matched_forwards,
        "matched_completed_updates": matched_completed,
        "motion_fields": counts,
        "forwards": forwards,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("segment-dir", "original-parquet", "selected-stats", "processor-config"):
        parser.add_argument("--" + flag, type=Path, required=True)
    for flag in ("context-sha256", "journal-sha256", "inventory-sha256"):
        parser.add_argument("--" + flag, required=True)
    parser.add_argument("--checkpoint-step", required=True, type=int)
    try:
        result = audit_motion(**vars(parser.parse_args(argv)))
        print(canonical_json_bytes(result).decode())
        return (
            0
            if result["normalization_status"] == "MATCHED_OBSERVED_FORWARD"
            and result["journal_status"] == "COMPLETE"
            else 2
        )
    except (ValueError, OSError) as exc:
        print(f"motion reconstruction refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
