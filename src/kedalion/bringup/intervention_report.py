"""Offline Table 7d episode intervention and per-cause event report."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from kedalion.bringup.rollout_journal import normalize
from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import sha256_hex, strict_json_loads
from kedalion.gates.gate2_common import InvalidEvidence
from kedalion.gates.post_session import (
    RolloutRecord,
    SessionHeader,
    _grading_block,
    _retained_digests,
)
from kedalion.safety.translog import verify_transition_bytes
from kedalion.stats import wilson_interval

TICK_FLAGS = {"SLEW_CLAMP": "SLEW_CLAMP", "PINCH_TRIP": "PINCH_RELEASE"}
EDGE_CAUSES = ("CAGE_REJECT", "WATCHDOG_HOLD", "THERMAL_PARK")
CAUSES = (*TICK_FLAGS, *EDGE_CAUSES)
ACTIVE = {"AUTONOMOUS_SUPERVISED", "SOFT_CLAMP_WARNING"}
WATCHDOG = {"DEADLINE_MISS", "FRAME_STALE", "HEARTBEAT_LOST", "LIVENESS_HOLD", "LIVENESS_FAULT"}


def _rows(data: bytes):
    rows = [strict_json_loads(line) for line in data.splitlines()]
    if any(not isinstance(row, dict) for row in rows):
        raise ValueError("expected JSONL objects")
    return rows


def _read_bound(root, filename, expected):
    path = root / filename
    if path.resolve() != path or not path.is_file():
        raise ValueError("bound source is missing or redirects outside the archive")
    data = path.read_bytes()
    if sha256_hex(data) != expected:
        raise ValueError(f"archive digest mismatch for {path.name}")
    return data


def _causes(edge):
    if edge["accepted"] and edge["event"] == "ESTOP_PRESSED":
        return {"ESTOP_PRESS"}
    if not edge["accepted"] or edge["from"] not in ACTIVE:
        return set()
    reason = edge["reason_code"]
    if not isinstance(reason, str):
        raise ValueError("invalid transition reason code")
    signals = {part.partition(":")[0] for part in reason.split(";")}
    causes = set()
    if edge["to"] == "HOLD" and edge["owner"] == "supervisor":
        causes.add("SUPERVISOR_HOLD")
        if "CAGE_HIT" in signals:
            causes.add("CAGE_REJECT")
        if signals & WATCHDOG:
            causes.add("WATCHDOG_HOLD")
    if edge["event"] == "CLASS_B_FAULT" and edge["to"] == "PARKING" and "TEMP_HI" in signals:
        causes.add("THERMAL_PARK")
    return causes


def _slot_counts(sidecar, transitions, index):
    counts = dict.fromkeys(CAUSES, 0)
    missing = {}
    hard = set()
    ticks, journal = normalize(
        _rows(sidecar) if sidecar is not None else [], transitions, expected_episode=index
    )
    if not ticks:
        return 0, counts, dict.fromkeys(CAUSES, "missing or empty rollout ticks"), None, journal
    previous_end = None
    for k, row in enumerate(ticks):
        if (
            row.get("phase") != "rollout"
            or type(row.get("episode_index")) is not int
            or row["episode_index"] != index
            or type(row.get("tick")) is not int
            or row["tick"] != k
        ):
            raise ValueError("rollout tick index, episode or phase differs from launcher source")
        start, read, send = (
            row.get("t_loop_start"),
            row.get("t_bus_read_end"),
            row.get("t_send_end"),
        )
        end = send if send is not None else read
        if (
            any(type(v) is not int or v < 0 for v in (start, read, end))
            or not start <= read <= end
            or (previous_end is not None and start <= previous_end)
        ):
            raise ValueError("invalid or overlapping rollout tick timestamps")
        if k == 0:
            first = start
        previous_end = end
        flags = row.get("flags")
        if flags is None:
            missing.update(dict.fromkeys(TICK_FLAGS, "flags absent on rollout tick"))
        elif not isinstance(flags, list) or any(not isinstance(f, str) for f in flags):
            raise ValueError("malformed rollout flags")
        else:
            for cause, flag in TICK_FLAGS.items():
                counts[cause] += flag in flags
    if not transitions:
        missing.update(dict.fromkeys(EDGE_CAUSES, "missing or empty transition source"))
        return len(ticks), counts, missing, None, journal
    edges = _rows(transitions)
    if verify_transition_bytes(transitions):
        raise ValueError("invalid transition chain")
    last = -1
    starts = []
    for edge in edges:
        stamp = edge.get("t_mono_ns")
        if (
            type(stamp) is not int
            or stamp < 0
            or stamp < last
            or type(edge.get("accepted")) is not bool
        ):
            raise ValueError("invalid transition clock or acceptance")
        last = stamp
        if edge["accepted"] and edge["event"] == "START_AUTO":
            starts.append(stamp)
        for cause in _causes(edge):
            if first <= stamp <= previous_end:
                if cause in counts:
                    counts[cause] += 1
                else:
                    hard.add(cause)
            elif stamp > previous_end and cause in counts:
                # A read-failure row may flush before its reaction. A source filename
                # spans setup and shutdown too, so this edge cannot be assigned to a tick.
                missing[cause] = "active-state reaction after final recorded rollout tick"
    if len(starts) != 1 or starts[0] > first:
        raise ValueError("transition log does not place START_AUTO before rollout ticks")
    if last < previous_end:
        missing.update(dict.fromkeys(EDGE_CAUSES, "transition log ends before final rollout tick"))
        return len(ticks), counts, missing, None, journal
    return len(ticks), counts, missing, sorted(hard), journal


def _source_digests(bundle):
    launchers, transitions = {}, {}
    for row in _rows((bundle / "steps.jsonl").read_bytes()):
        if row.get("step") != "input" or row.get("block") != "evaluation":
            continue
        name = row.get("file")
        if not isinstance(name, str):
            raise ValueError("invalid input filename")
        if name.startswith("rollouts/slot_"):
            target, key = launchers, name
        elif name.startswith("transitions/"):
            target, key = transitions, (row["slot"], name)
        else:
            continue
        if key in target:
            raise ValueError("repeated source binding")
        target[key] = row["sha256"]
    return launchers, transitions


def _slot_sources(launcher, sessions, transition_steps, order, used):
    session, name = launcher["session_id"], launcher["sidecar"]
    if not isinstance(session, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", session):
        raise ValueError("invalid launcher session ID")
    stem = launcher.get("transitions")
    if name is None and launcher.get("sidecar_sha256") is not None:
        raise ValueError("digest without a sidecar")
    if stem is None and launcher.get("transitions_sha256") is not None:
        raise ValueError("digest without a transition log")
    if name is not None and stem is not None and name != stem:
        raise ValueError("transition and sidecar names differ")
    source = name or stem
    if source is None:
        return None, None, None
    match = re.fullmatch(r"rollout_([0-9]+)\.jsonl", source)
    if not match or source != f"rollout_{int(match[1]):06d}.jsonl" or (session, source) in used:
        raise ValueError("invalid or repeated rollout source")
    used.add((session, source))
    folder = sessions / session
    data = (
        None if name is None else _read_bound(folder, "sidecar/" + name, launcher["sidecar_sha256"])
    )
    edges = None
    if stem is not None:
        key = (order, "transitions/" + stem)
        if transition_steps.pop(key, None) != launcher["transitions_sha256"]:
            raise ValueError("transition binding disagrees with launcher")
        edges = _read_bound(folder, key[1], launcher["transitions_sha256"])
    return data, edges, int(match[1])


def _condition(slots):
    n = len(slots)
    k = sum(s["graded_hard_intervention"] for s in slots)
    soft = {}
    for cause in CAUSES:
        covered = [s for s in slots if cause not in s["unavailable"]]
        ticks = sum(s["ticks"] for s in covered)
        count = sum(s["soft_counts"][cause] for s in covered)
        soft[cause] = {
            "count_on_covered_slots": count,
            "ticks_on_covered_slots": ticks,
            "covered_episodes": len(covered),
            "per_1000_ticks": 1000 * count / ticks if ticks and len(covered) == n else None,
        }
    return {"hard": {"k": k, "n": n, "wilson_95": list(wilson_interval(k, n))}, "soft": soft}


def intervention_report(bundle: Path, evaluation_dir: Path, sessions_dir: Path) -> dict:
    bundle = Path(bundle)
    problems = verify_bundle(bundle)
    if problems:
        raise ValueError(f"bundle integrity: {problems[0]}")
    header = SessionHeader.model_validate(strict_json_loads((bundle / "session.json").read_bytes()))
    if header.grading_layout is None:
        raise ValueError("evaluation archive needs the retained schedule and reconciled grades")
    grading = bundle / "grading/evaluation"
    grades_file = grading / "grades.jsonl"
    try:
        proof = _grading_block(
            bundle,
            "evaluation",
            header.grading_layout.blocks["evaluation"],
            _retained_digests(bundle),
        )
    except InvalidEvidence as error:
        raise ValueError(f"invalid retained evaluation grading proof: {error}") from error
    status = proof["status"]
    schedule = strict_json_loads((grading / "schedule.json").read_bytes())
    grades = _rows(grades_file.read_bytes())
    rollouts = [
        RolloutRecord.model_validate(row) for row in _rows((bundle / "rollouts.jsonl").read_bytes())
    ]
    if (
        not isinstance(schedule, list)
        or not schedule
        or not len(schedule) == len(grades) == len(rollouts)
    ):
        raise ValueError("scheduled, graded and evaluated slots must be nonempty and match")
    if {g["order"] for g in grades} != set(range(len(schedule))) or any(
        type(g["order"]) is not int for g in grades
    ):
        raise ValueError("duplicate or incomplete grade coverage")
    by_slot = {grade["order"]: grade for grade in grades}
    records, transition_steps = _source_digests(bundle)
    slots, used = [], set()
    for i, (slot, row) in enumerate(zip(schedule, rollouts, strict=True)):
        grade = by_slot[i]
        if (
            type(slot["order"]) is not int
            or slot["order"] != i
            or row.episode_ix != i
            or not slot["alias"] == grade["alias"] == row.alias
            or slot["ic_id"] != row.ic_id
            or grade["intervened"] is not row.hard_intervention
        ):
            raise ValueError("episode identity or hard intervention differs from slot and grade")
        name = f"rollouts/slot_{i:03d}.json"
        launcher_digest = records.pop(name)
        launcher = strict_json_loads(
            _read_bound(Path(evaluation_dir).resolve(), name, launcher_digest)
        )
        if (
            type(launcher["order"]) is not int
            or launcher["order"] != i
            or launcher["alias"] != row.alias
            or launcher["ic_id"] != row.ic_id
            or launcher["started_at_utc"] != row.started_at_utc
            or launcher["checkpoint_sha256"] != row.checkpoint_digest
        ):
            raise ValueError("launcher does not describe the graded episode")
        side, edges, index = _slot_sources(
            launcher, Path(sessions_dir).resolve(), transition_steps, i, used
        )
        ticks, counts, missing, hard, journal = _slot_counts(side, edges, index)
        slots.append(
            {
                "order": i,
                "condition": row.condition,
                "ic_id": row.ic_id,
                "session_id": launcher["session_id"],
                "checkpoint_digest": row.checkpoint_digest,
                "launcher_sha256": launcher_digest,
                "sidecar_sha256": launcher.get("sidecar_sha256"),
                "transitions_sha256": launcher.get("transitions_sha256"),
                "graded_hard_intervention": row.hard_intervention,
                "observed_hard_causes": hard,
                "ticks": ticks,
                **({"rollout_journal": journal} if journal else {}),
                "soft_counts": {
                    cause: None if cause in missing else counts[cause] for cause in CAUSES
                },
                "unavailable": missing,
            }
        )
    if records or transition_steps:
        raise ValueError("unmatched launcher or transition source bindings")
    return {
        "schema_id": "kedalion.intervention-report.v1",
        "bundle_manifest_sha256": sha256_hex((bundle / "manifest.json").read_bytes()),
        "grade_status": status,
        "slots": slots,
        "conditions": {
            c: _condition([s for s in slots if s["condition"] == c])
            for c in sorted({s["condition"] for s in slots})
        },
        "intervention_tick_ratio": None,
        "physical_stop_by_cause": None,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("--bundle", "--evaluation-dir", "--sessions-dir"):
        parser.add_argument(flag, required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        result = intervention_report(args.bundle, args.evaluation_dir, args.sessions_dir)
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
