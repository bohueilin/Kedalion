"""F-04 offline S9 geometry for sampled shutdown observations and completed sent targets."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from kedalion.bringup.joint_map import MAPPING, MODEL
from kedalion.evidence.canonical import canonical_digest, sha256_hex, strict_json_loads
from kedalion.safety.stop_actions import TORQUE_OFF_STATES
from kedalion.safety.translog import verify_transition_bytes
from kedalion.sim.cage import CageChecker, CageConfig
from kedalion.sim.hygiene import ModelSettings
from kedalion.sim.model import MOTORS, JointMapping, bimanual_model, file_sha256, lerobot_to_model
from kedalion.sim.replay_residual_setup import compile_pinned_model, prepare_model

KEYS = {f"{side}_{m}.pos" for side in ("left", "right") for m in MOTORS}
CLEANUP_STATES = {"HOLD", "PARKING", "PARKED", "E_STOP_ACTIVE", "FAULT_LATCHED"}


def _source(path, expected):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"missing or redirected source {path.name}")
    data = path.read_bytes()
    if sha256_hex(data) != expected:
        raise ValueError(f"source digest mismatch for {path.name}")
    return data


def _rows(data):
    result = [strict_json_loads(line) for line in data.splitlines()]
    if any(not isinstance(r, dict) for r in result):
        raise ValueError("JSONL records must be objects")
    return result


def load_cleanup(session, name, side_sha, log_sha):
    session = Path(session)
    m = re.fullmatch(r"(park|shutdown)_([0-9]{6,}|[0-9]{8}T[0-9]{6})\.jsonl", name)
    if m is None:
        raise ValueError("expected a produced PARK or shutdown sidecar basename")
    kind, key = m.groups()
    if "T" in key:
        datetime.strptime(key, "%Y%m%dT%H%M%S")
        if kind != "shutdown":
            raise ValueError("timestamped files are recording shutdowns")
        log = key + ".jsonl"
    else:
        if f"{int(key):06d}" != key:
            raise ValueError("invalid rollout index")
        log = f"rollout_{key}.jsonl"
    if any(p.is_symlink() for p in (session, session / "sidecar", session / "transitions")):
        raise ValueError("archive directories must not redirect")
    side = _source(session / "sidecar" / name, side_sha)
    trace = _source(session / "transitions" / log, log_sha)
    edges = _rows(trace)
    if not edges or verify_transition_bytes(trace):
        raise ValueError("invalid or empty supervisor transition chain")
    last = -1
    for e in edges:
        t = e.get("t_mono_ns")
        if type(e.get("accepted")) is not bool or type(t) is not int or t < 0 or t < last:
            raise ValueError("invalid transition timing or acceptance")
        last = t
    if edges[0]["from"] != "IDLE":
        raise ValueError("expected entire connection transition chain from IDLE")
    return {
        "sidecar_name": name,
        "sidecar_sha256": side_sha,
        "transitions_name": log,
        "transitions_sha256": log_sha,
        "observations": _rows(side),
        "edges": edges,
    }


def _interval(row, first, last):
    a, b = row.get(first), row.get(last)
    for x in (a, b):
        if x is not None and (type(x) is not int or x < 0):
            raise ValueError("invalid monotonic timestamp")
    if a is not None and b is not None and b < a:
        raise ValueError("backwards timestamp interval")
    return a, b


def _full(pose):
    if not isinstance(pose, dict) or pose.keys() != KEYS:
        return False
    if any(type(v) not in (int, float) or not math.isfinite(v) for v in pose.values()):
        raise ValueError("nonfinite or nonnumeric joint value")
    return True


def _state(t, changes, times):
    if t is None or not times or t < times[0]:
        return None
    left, right = bisect_left(times, t), bisect_right(times, t)
    if left != right:
        return "TRANSITION_TIME_TIE"
    return changes[right - 1]["to"]


def coverage_report(cleanup, evaluate):
    edges = cleanup["edges"]
    changes = [e for e in edges if e["accepted"] and e["from"] != e["to"]]
    times = [e["t_mono_ns"] for e in changes]
    scores = {"measured": defaultdict(Counter), "goal": defaultdict(Counter)}
    records = []
    last_tick = -1
    missing = 0
    last_stamp = None
    first_stamp = None
    unknown_sends = 0

    def sample(status, clock, pose):
        result = {
            "status": status,
            "state_at_end": _state(clock[1], changes, times),
            "state_time_coverage": (
                "no_timestamp"
                if clock[1] is None
                else "after_last_logged_event"
                if clock[1] > edges[-1]["t_mono_ns"]
                else "within_logged_interval"
            ),
            "start_ns": clock[0],
            "end_ns": clock[1],
        }
        if status == "scored":
            result["geometry"] = evaluate(pose)
        return result

    for ix, row in enumerate(cleanup["observations"]):
        keyed = "tick" in row
        if keyed:
            tick = row["tick"]
            if (
                type(tick) is not int
                or tick <= last_tick
                or row.get("phase") != "shutdown"
                or "episode_index" not in row
                or row["episode_index"] is not None
            ):
                raise ValueError("invalid shutdown tick, phase or episode identity")
            missing += tick - last_tick - 1
            last_tick = tick
        else:
            if any(
                k in row
                for k in (
                    "phase",
                    "episode_index",
                    "q_follower",
                    "t_bus_read_start",
                    "t_bus_read_end",
                )
            ):
                raise ValueError("observation missing its tick identity")
            tick = None
        flags = row.get("flags")
        if not isinstance(flags, list) or any(not isinstance(v, str) for v in flags):
            raise ValueError("invalid sidecar flags")
        read = _interval(row, "t_bus_read_start", "t_bus_read_end")
        send = _interval(row, "t_send_start", "t_send_end")
        instants = [t for t in (*read, *send) if t is not None]
        if instants:
            if instants[0] < edges[0]["t_mono_ns"]:
                raise ValueError("cleanup predates the supplied connection transition log")
            if instants != sorted(instants) or (
                last_stamp is not None and instants[0] < last_stamp
            ):
                raise ValueError("overlapping or reversed sidecar timing")
            if first_stamp is None:
                first_stamp = instants[0]
            last_stamp = instants[-1]
        measured = row.get("q_follower")
        goal = row.get("a_clamped")
        if not keyed:
            m = g = "unkeyed"
            unknown_sends += None not in send
        else:
            if "READ_FAIL" in flags or row.get("read_error") is not None:
                m = "read_failed"
            elif "read_error" not in row:
                m = "unknown_read_status"
            elif None in read:
                m = "incomplete_read_interval"
            elif not _full(measured):
                m = "incomplete_pose"
            else:
                m = "scored"
            if send == (None, None) and goal == {}:
                g = "suppressed_read_fail" if "HOLD_READ_FAIL" in flags else "no_completed_send"
            elif None in send:
                g = "incomplete_send_interval"
            elif not _full(goal):
                g = "incomplete_pose"
            else:
                g = "scored"
        record = {
            "line": ix,
            "tick": tick,
            "flags": flags,
            "measured": sample(m, read, measured),
            "goal": sample(g, send, goal),
        }
        for which in scores:
            for family, info in record[which].get("geometry", {}).get("classes", {}).items():
                scores[which][family][info["response"]] += 1
        records.append(record)
    stats = {which: Counter(row[which]["status"] for row in records) for which in scores}
    events = []
    for e in edges:
        if e["to"] not in CLEANUP_STATES and e["from"] not in CLEANUP_STATES:
            continue
        t = e["t_mono_ns"]
        window = (
            "unknown"
            if first_stamp is None
            else "before"
            if t < first_stamp
            else "after"
            if t > last_stamp
            else "within"
        )
        events.append(
            {
                k: e.get(k)
                for k in ("sequence", "t_mono_ns", "from", "to", "event", "accepted", "reason_code")
            }
            | {"window": window}
        )
    return {
        "scope": "RETROSPECTIVE_SAMPLED_MODEL_GEOMETRY",
        "rows": records,
        "transition_events": events,
        "coverage": {
            "rows": len(records),
            "keyed_ticks": sum(r["tick"] is not None for r in records),
            "unkeyed_rows": stats["measured"]["unkeyed"],
            "unkeyed_completed_send_intervals": unknown_sends,
            "measured_scored": stats["measured"]["scored"],
            "goals_scored": stats["goal"]["scored"],
            "completed_goals_ending_in_logged_torque_off_state": sum(
                r["goal"]["status"] == "scored" and r["goal"]["state_at_end"] in TORQUE_OFF_STATES
                for r in records
            ),
            "tick_index_gaps": missing,
            "first_recorded_ns": first_stamp,
            "last_recorded_ns": last_stamp,
            "channel_status_counts": stats,
            "class_response_counts": scores,
        },
        "last_logged_state": edges[-1]["to"],
        "torque_off_state_seen_in_log": any(e["to"] in TORQUE_OFF_STATES for e in changes),
        "observed_physical_release": None,
    }


def _setup(root, packet):
    snap = packet["hardware_snapshot"]
    hashes = {p: snap["configs"][p]["sha256"] for p in (MODEL, MAPPING)}
    if any(file_sha256(root / p) != sha for p, sha in hashes.items()):
        raise ValueError("setup config differs from recorded snapshot")
    manifest = snap["calibration_manifest"]
    cal = root / "calibration/manifest.json"
    data = _source(cal, manifest["sha256"])
    if manifest["value"] != strict_json_loads(data):
        raise ValueError("calibration manifest differs from recorded snapshot")
    settings = ModelSettings.from_yaml(root / MODEL)
    offset = settings.right_base_offset_m
    yaw = settings.right_base_yaw_rad
    if offset is None or yaw is None or not all(math.isfinite(v) for v in (*offset, yaw)):
        raise ValueError("recorded base transform missing, nonfinite or TBD-measure")
    _, units, proof = prepare_model(root, {canonical_digest(manifest["value"])})
    model = compile_pinned_model(
        root / settings.xml, settings, loader=lambda xml: bimanual_model(xml, offset, yaw)
    )
    cfg = CageConfig.from_yaml(root / MODEL)
    checker = CageChecker(model, cfg)
    mapping = JointMapping.bimanual(units["left"], units["right"])
    if any(file_sha256(root / p) != sha for p, sha in hashes.items()):
        raise ValueError("setup config changed during verification")

    def evaluate(q):
        check = checker.check(lerobot_to_model(q, mapping))
        classes = {}
        for family, d in check.min_distance_m.items():
            response = (
                "HOLD" if d < cfg.hold_m(family) else "SLOW" if d < cfg.slow_m(family) else "OK"
            )
            classes[family] = {"response": response, "capped_min_m": d}
        return {"response": check.response, "classes": classes}

    return evaluate, proof | {
        "right_base_offset_m": list(offset),
        "right_base_yaw_rad": yaw,
        "distance_cap_m": max(cfg.slow_m(k) for k in checker.classes),
    }


def analyse(root, session, name, side_sha, log_sha, provenance, provenance_sha):
    root, session = Path(root), Path(session)
    packet = strict_json_loads(_source(Path(provenance), provenance_sha))
    if packet["session_id"] != session.name:
        raise ValueError("session identity differs from setup provenance")
    cleanup = load_cleanup(session, name, side_sha, log_sha)
    evaluate, proof = _setup(root, packet)
    return {
        "schema_id": "kedalion.park-diagnostic.v1",
        "session_id": session.name,
        "inputs": {k: v for k, v in cleanup.items() if k not in ("observations", "edges")}
        | {"provenance_sha256": provenance_sha},
        "setup": proof,
        **coverage_report(cleanup, evaluate),
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--setup-root", required=True, type=Path)
    p.add_argument("--session-dir", required=True, type=Path)
    p.add_argument("--sidecar", required=True)
    p.add_argument("--sidecar-sha256", required=True)
    p.add_argument("--transitions-sha256", required=True)
    p.add_argument("--provenance", required=True, type=Path)
    p.add_argument("--provenance-sha256", required=True)
    args = p.parse_args(argv)
    try:
        result = analyse(
            args.setup_root,
            args.session_dir,
            args.sidecar,
            args.sidecar_sha256,
            args.transitions_sha256,
            args.provenance,
            args.provenance_sha256,
        )
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as e:
        print(f"cannot score PARK cleanup: {e}", file=sys.stderr)
        return 2
    print(json.dumps(result, allow_nan=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
