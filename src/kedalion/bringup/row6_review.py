"""Read a selected Table 8e row-6 trial from its independently pinned aggregate."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from kedalion.bringup.injection_logs import row6_failed_read, row6_reaction
from kedalion.bringup.intervention_report import _read_bound
from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads
from kedalion.safety.translog import verify_transition_bytes


def _rows(data):
    rows = [strict_json_loads(line) for line in data.splitlines()]
    if any(not isinstance(row, dict) for row in rows):
        raise ValueError("expected row-6 JSONL objects")
    return rows


def _source_index(bundle, digest):
    if bundle.is_symlink() or not bundle.is_dir():
        raise ValueError("supply the original sealed row-6 directory")
    problems = verify_bundle(bundle)
    if problems:
        raise ValueError(f"row-6 bundle integrity: {problems[0]}")
    data = (bundle / "SHA256SUMS").read_bytes()
    if sha256_hex(data) != digest:
        raise ValueError("independent SHA256SUMS digest differs")
    return {name: sha for sha, name in (line.split("  ", 1) for line in data.decode().splitlines())}


def _stamp(value):
    return type(value) is int and value >= 0


def _observations(root, names, pins):
    items = []
    tick_id_gaps = 0
    for name in names:
        prior_tick, prior_start = -1, -1
        for index, row in enumerate(_rows(_read_bound(root, name, pins[name]))):
            tick, start = row.get("tick"), row.get("t_loop_start")
            read, end = row.get("t_bus_read_start"), row.get("t_bus_read_end")
            if not all(_stamp(t) for t in (tick, start, read, end)):
                raise ValueError(
                    "unkeyed operation or missing keyed read timestamps in row-6 source"
                )
            if start <= prior_start or tick <= prior_tick or not start <= read <= end:
                raise ValueError("invalid row-6 read or per-file chronology")
            tick_id_gaps += tick - prior_tick - 1
            items.append((start, {"file": name, "line": index + 1, "tick": tick}, row))
            prior_tick, prior_start = tick, start
    items.sort(key=lambda item: item[0])
    if len({t for t, _, _ in items}) != len(items):
        raise ValueError("different keyed observations share a loop start")
    return items, tick_id_gaps


def _failure(ref, row):
    if row.get("read_error") is not None:
        err = row["read_error"]
        if not isinstance(err, str):
            raise ValueError("invalid observation read error")
        kind = (
            "OBSERVATION_TIMEOUT" if err.startswith("TimeoutError:") else "OBSERVATION_READ_ERROR"
        )
    elif isinstance(row.get("status_byte"), str):
        kind = "STATUS_REGISTER_ERROR"
    else:
        kind = "TELEMETRY_REGISTER_ERROR"
    return ref | {
        "kind": kind,
        "read_error": row.get("read_error"),
        "status_error": row.get("status_byte") if isinstance(row.get("status_byte"), str) else None,
        "telemetry_errors": {
            k: v for k, v in (row.get("telemetry") or {}).items() if isinstance(v, str)
        },
        "read_start_ns": row["t_bus_read_start"],
        "observation_read_end_ns": row["t_bus_read_end"],
    }


def _goals(items, deadline):
    before = None
    completed, partial, crossing = [], [], []
    for loop, ref, row in items:
        start, end = row.get("t_send_start"), row.get("t_send_end")
        goals = row.get("a_clamped")
        if goals is not None and (
            not isinstance(goals, dict)
            or any(type(v) not in (int, float) or not math.isfinite(v) for v in goals.values())
        ):
            raise ValueError("invalid row-6 returned goal map")
        if any(
            t is not None and (not _stamp(t) or t < row["t_bus_read_end"]) for t in (start, end)
        ):
            raise ValueError("invalid goal timing in row-6 sidecar")
        if start is not None and end is not None and end < start:
            raise ValueError("reversed goal timing in row-6 sidecar")
        if start is None and end is None and not goals:
            continue
        info = ref | {"send_start_ns": start, "send_end_ns": end, "returned_goal": goals}
        if deadline is None:
            continue
        if start is not None and end is not None and goals:
            if end < deadline:
                if before is None or before["send_end_ns"] < end:
                    before = info
            elif start < deadline:
                crossing.append(info)
            else:
                completed.append(info)
        else:
            latest = end if end is not None else start if start is not None else loop
            if latest >= deadline:
                kind = (
                    "START_ONLY" if start is not None and end is None else "INCOMPLETE_GOAL_MARKERS"
                )
                partial.append(info | {"kind": kind})
    return {
        "last_returned_goal_before_failure": before,
        "completed_goal_calls_after_failure": completed,
        "partial_goal_markers_after_failure": partial,
        "completed_calls_spanning_failure": crossing,
    }


def _selected(rows, trial):
    if any(type(row.get("seed")) is not int or row["seed"] < 0 for row in rows):
        raise ValueError("invalid row-6 seed index")
    selected = [r for r in rows if r["seed"] == trial]
    if len(selected) > 1:
        raise ValueError("duplicate selected row-6 injection or summary")
    return selected


def examine(bundle, digest, trial):
    bundle = Path(bundle)
    if type(trial) is not int or trial < 0:
        raise ValueError("supply a nonnegative row-6 trial index")
    pins = _source_index(bundle, digest)
    root = bundle.resolve()
    primary = f"sidecar_{trial:03d}.jsonl"
    transition = f"transitions_{trial:03d}.jsonl"
    siblings = sorted(
        name
        for name in pins
        if name.startswith(f"session_{trial:03d}_") and name.endswith(".jsonl") and "/" not in name
    )
    if (
        not siblings
        or primary not in pins
        or transition not in pins
        or "summary.json" not in pins
        or "injections.jsonl" not in pins
    ):
        raise ValueError(
            "missing sealed primary, sibling inventory, transitions or summary for trial index"
        )
    aliases = [name for name in siblings if pins[name] == pins[primary]]
    if not aliases:
        raise ValueError("sealed primary does not match any selected trial sibling")
    summary = strict_json_loads(_read_bound(root, "summary.json", pins["summary.json"]))
    if summary.get("row") != 6:
        raise ValueError("not a row-6 measurement")
    recorded = _selected(summary["bus_loss_trials"], trial)
    projection = _selected(
        _rows(_read_bound(root, "injections.jsonl", pins["injections.jsonl"])), trial
    )
    fields = ("injection_class", "seed", "deadline_tick", "reaction_tick", "reaction")
    expected = [{key: r[key] for key in fields} for r in recorded]
    if canonical_json_line(projection) != canonical_json_line(expected):
        raise ValueError("selected injection row differs from the recorded row-6 trial")

    data = _read_bound(root, transition, pins[transition])
    edges = _rows(data)
    if verify_transition_bytes(data) or not edges or edges[0].get("from") != "IDLE":
        raise ValueError("need a valid original row-6 connection transition chain")
    times = [e.get("t_mono_ns") for e in edges]
    if (
        not all(_stamp(t) for t in times)
        or times != sorted(times)
        or any(type(e.get("accepted")) is not bool for e in edges)
    ):
        raise ValueError("invalid row-6 transition clocks or acceptance values")
    items, gaps = _observations(root, siblings, pins)
    k = next((i for i, (_, _, row) in enumerate(items) if row6_failed_read(row)), None)
    if bool(recorded) != (k is not None) or (
        recorded
        and (
            recorded[0].get("injection_class") != "servo_bus_loss"
            or type(recorded[0].get("deadline_tick")) is not int
            or recorded[0]["deadline_tick"] != k
        )
    ):
        raise ValueError("raw first failure disagrees with sealed row-6 trial")
    failure = _failure(items[k][1], items[k][2]) if k is not None else None
    deadline = failure["read_start_ns"] if failure is not None else None
    if recorded:
        chronological = [row for _, _, row in items]
        for field, state in (("hold_tick", "HOLD"), ("fault_tick", "FAULT_LATCHED")):
            index, _ = row6_reaction(chronological, edges, deadline, state)
            if canonical_json_line(index) != canonical_json_line(recorded[0][field]):
                raise ValueError(f"recorded {field} differs from raw reaction window")
    changes = [
        {
            key: e[key]
            for key in ("sequence", "from", "to", "event", "owner", "reason_code", "t_mono_ns")
        }
        for e in edges
        if deadline is not None
        and e["accepted"]
        and e["from"] != e["to"]
        and e["t_mono_ns"] >= deadline
    ]
    return {
        "schema_id": "kedalion.row6-host-review.v1",
        "report_only": True,
        "trial_index": trial,
        "sources": {
            "sha256sums": digest,
            "primary_aliases": aliases,
            "files": {
                name: pins[name]
                for name in [primary, *siblings, transition, "summary.json", "injections.jsonl"]
            },
        },
        "recorded_trial": recorded[0] if recorded else None,
        "first_failure": failure,
        **_goals(items, deadline),
        "accepted_edges_after_failure": changes,
        "monitor_contact_open_edges": [
            e
            for e in changes
            if e["event"] == "ESTOP_PRESSED" and e["reason_code"] == "S1 monitoring contact open"
        ],
        "coverage": {
            "keyed_observations": len(items),
            "missing_writer_tick_ids_in_files": gaps,
            "last_observation_read_end_ns": max(
                (r["t_bus_read_end"] for _, _, r in items), default=None
            ),
            "last_transition_ns": times[-1],
        },
        "physical_observations": dict.fromkeys(
            ("heartbeat_edges", "relay_drive", "distal_motor_power", "settling")
        ),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--trial", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        result = examine(args.bundle, args.sha256, args.trial)
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        print(f"Row-6 review refused: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
