"""Task 1 cumulative milestone counts from a frozen rubric and one block's sealed grades."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from kedalion.bringup.evaluation import derive_schedule, launch_binding_failures
from kedalion.bringup.grade_seal import (
    GRADES_DIR,
    RECORD_FIELDS,
    UNBLINDING,
    parse_grade_rows,
    utc_instant,
)
from kedalion.bringup.grader_agreement import verified_grading_inputs
from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex, strict_json_loads
from kedalion.experiments.spec import ExperimentSpec, spec_file_bytes

# Appendix Table 7d, Task 1. The owner adds the video grading instructions before freezing.
STAGES = ("grasp", "handover_accepted", "seated", "rotated_past_mark")
RUBRIC = {
    "schema_id": "kedalion.task1-milestone-rubric.v1",
    "task": "task1-portafilter-replica",
    "stages": list(STAGES),
    "seated_tolerance_deg": 15,
    "grading_instructions": "",
}
FIELD = "task1_milestones"


def _git(repo: Path, *args: str) -> bytes:
    # Read only named local objects. Disable replacement refs, lazy fetch and plumbing
    # environment overrides which could otherwise redirect reads to a different checkout.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_NO_LAZY_FETCH"] = "1"
    proc = subprocess.run(
        ["git", "--no-replace-objects", "-c", "protocol.allow=never", "-C", str(repo), *args],
        env=env,
        capture_output=True,
    )
    if proc.returncode:
        raise ValueError("the named freeze commit or ExperimentSpec blob is unavailable locally")
    return proc.stdout


def _prereg(block, repo, commit, rubric, files):
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", commit):
        raise ValueError("provide the freeze commit's full object id")
    if _git(repo, "cat-file", "-t", commit).strip() != b"commit":
        raise ValueError("freeze witness must be a Git commit")
    files["plan.json"] = (block / "plan.json").read_bytes()
    plan = strict_json_loads(files["plan.json"])
    path = plan["experiment_spec"]
    if (
        not isinstance(path, str)
        or not path.startswith("experiments/")
        or any(part in {"", ".", ".."} or "\\" in part for part in path.split("/"))
    ):
        raise ValueError("experiment_spec must be a repository-relative experiments path")
    blob = _git(repo, "cat-file", "blob", f"{commit}:{path}")
    spec = ExperimentSpec.model_validate_json(blob)
    if blob != spec_file_bytes(spec) or plan.get("experiment_spec_sha256") != sha256_hex(blob):
        raise ValueError("launch plan does not bind the committed canonical ExperimentSpec file")
    files["committed_spec"] = blob
    files["rubric"] = rubric.read_bytes()
    if sha256_hex(files["rubric"]) != spec.rubric_sha256 or spec.task != RUBRIC["task"]:
        raise ValueError("Task 1 spec must bind the supplied raw rubric bytes")
    actual = strict_json_loads(files["rubric"])
    if (
        not isinstance(actual, dict)
        or not isinstance(actual.get("grading_instructions"), str)
        or (actual | {"grading_instructions": ""} != RUBRIC)
    ):
        raise ValueError("expected the structured Task 1 cumulative rubric from Table 7d")
    errors = launch_binding_failures(plan, blob)
    aliases, slots = derive_schedule(plan)
    schedule = [asdict(s) for s in slots]
    stored = strict_json_loads(files["schedule.json"])
    if canonical_json_bytes(stored) != canonical_json_bytes(schedule):
        errors.append("schedule differs from the launch plan's seeded draw")
    if len(aliases) not in (1, 2) or set(aliases.values()) != {spec.checkpoint_digest}:
        errors.append("block needs the preregistered checkpoint under one alias or an A/A pair")
    if plan.get("condition") not in {c.name for c in spec.conditions}:
        errors.append("condition absent from the frozen ExperimentSpec")
    if errors:
        raise ValueError("; ".join(errors))
    starts, ends = [], []
    for slot in schedule:
        name = f"rollouts/slot_{slot['order']:03d}.json"
        files[name] = (block / name).read_bytes()
        row = strict_json_loads(files[name])
        bound = {k: row.get(k) for k in slot}
        if (
            canonical_json_bytes(bound) != canonical_json_bytes(slot)
            or row.get("checkpoint_sha256") != aliases[slot["alias"]]
        ):
            raise ValueError(f"{name}: launcher record differs from the frozen slot")
        start, end = utc_instant(row.get("started_at_utc")), utc_instant(row.get("ended_at_utc"))
        if start is None or end is None or end < start or (ends and start < ends[-1]):
            raise ValueError(f"{name}: missing, invalid or overlapping launcher times")
        starts.append(start)
        ends.append(end)
    commit_time = datetime.fromtimestamp(int(_git(repo, "show", "-s", "--format=%ct", commit)), UTC)
    frozen_at = utc_instant(spec.frozen_at_utc)
    if frozen_at is None or max(commit_time, frozen_at) >= starts[0]:
        raise ValueError("the spec and its Git witness must precede the first supplied slot")
    witness = {
        "scope": "supplied_block_only",
        "freeze_commit": commit,
        "commit_time_utc": commit_time.isoformat(),
        "spec_frozen_at_utc": spec.frozen_at_utc,
        "first_slot_start_utc": starts[0].isoformat(),
        "spec_path": str(PurePosixPath(path)),
        "spec_file_sha256": sha256_hex(blob),
        "spec_semantic_sha256": spec.digest(),
        "rubric_sha256": spec.rubric_sha256,
        "aa_schedule_preregistered": spec.aa_schedule is not None if len(aliases) == 2 else None,
        "time_basis": "local Git committer and launcher clocks",
    }
    return schedule, plan["condition"], len(aliases) == 2, ends[-1], witness


def _vote(row):
    def missing(reason):
        return {"score_0_to_4": None, "reason": reason}

    if not row or FIELD not in row:
        return missing("missing_milestones")
    values = row[FIELD]
    if (
        not isinstance(values, dict)
        or set(values) != set(STAGES)
        or any(type(values[key]) is not bool for key in STAGES)
    ):
        return missing("incomplete_or_nonboolean_milestones")
    flags = [values[key] for key in STAGES]
    if flags != sorted(flags, reverse=True):
        return missing("noncumulative_milestones")
    if row["success"] and not all(flags):
        return missing("binary_success_without_final_milestone")
    return {"score_0_to_4": sum(flags), "reason": None}


def _final(row, sealed, votes, bound):
    result = _vote(row)
    supporters = []
    if not bound:
        result = {"score_0_to_4": None, "reason": "no_reconciliation_bound_at_unblinding"}
    elif result["reason"] is None:
        named = row.get("grader")
        for g, original in sealed.items():
            if named in sealed and g != named:
                continue
            if votes[g]["reason"] is None and all(
                original.get(k) == row.get(k) for k in (*RECORD_FIELDS, FIELD)
            ):
                supporters.append(g)
        if not supporters:
            result = {"score_0_to_4": None, "reason": "no_matching_whole_first_grade"}
    return {**result, "supporting_graders": supporters}


def _counts(slots, grader):
    by_alias = {}
    for alias in sorted({s["alias"] for s in slots}):
        scoped = [s for s in slots if s["alias"] == alias]
        votes = [
            (s["final"] if grader is None else s["votes"][grader])["score_0_to_4"] for s in scoped
        ]
        known = [v for v in votes if v is not None]
        by_alias[alias] = {
            "scheduled": len(scoped),
            "graded": len(known),
            "stage_counts": {
                key: sum(v >= i for v in known) if known else None
                for i, key in enumerate(STAGES, 1)
            },
        }
    return by_alias


def milestone_report(
    block: Path, repo: Path, commit: str, rubric: Path, reconciled_grades: Path | None = None
) -> dict:
    files, proof = verified_grading_inputs(block, reconciled_grades)
    schedule, condition, aa, end, witness = _prereg(block, repo, commit, rubric, files)
    original = {}
    for g in proof.graders:
        seal = strict_json_loads(files[f"{GRADES_DIR}/{g}.json"])
        if utc_instant(seal["sealed_at_utc"]) < end:
            raise ValueError(f"{g}: seal precedes the end of this block")
        if any("grader" in r and r["grader"] != g for r in seal["rows"]):
            raise ValueError(f"{g}: first grade attributed to another grader")
        original[g] = {r["order"]: r for r in seal["rows"]}
    merged = {r["order"]: r for r in parse_grade_rows(files.get("grades.jsonl", b""))}
    bound = bool(strict_json_loads(files.get(UNBLINDING, b"{}")).get("reconciled_grades_sha256"))
    slots = []
    for slot in schedule:
        i = slot["order"]
        sealed = {g: rows[i] for g, rows in original.items()}
        votes = {g: _vote(row) for g, row in sealed.items()}
        slots.append({**slot, "votes": votes, "final": _final(merged.get(i), sealed, votes, bound)})
    statuses = [v["reason"] is None for s in slots for v in [s["final"], *s["votes"].values()]]
    return {
        "schema_id": "kedalion.task1-milestone-report.v1",
        "status": "REPORTED" if all(statuses) else ("PARTIAL" if any(statuses) else "UNAVAILABLE"),
        "condition": condition,
        "block_kind": "A/A" if aa else "evaluation",
        "prospectivity": witness,
        "seal_status": proof.status,
        "solo_fallback": proof.solo_fallback,
        "independence": proof.independence,
        "slots": slots,
        "individual": {g: _counts(slots, g) for g in proof.graders},
        "adjudicated": _counts(slots, None),
        "sources_sha256": {k: sha256_hex(v) for k, v in sorted(files.items())},
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("template", help="print the prospective rubric template")
    report = sub.add_parser("report", help="read one completed original launcher block")
    for flag in ("evidence-dir", "repo", "rubric"):
        report.add_argument("--" + flag, type=Path, required=True)
    report.add_argument("--freeze-commit", required=True)
    report.add_argument("--grades", type=Path)
    args = parser.parse_args(argv)
    try:
        result = (
            RUBRIC
            if args.command == "template"
            else milestone_report(
                args.evidence_dir, args.repo, args.freeze_commit, args.rubric, args.grades
            )
        )
    except (KeyError, AttributeError, TypeError, ValueError, OSError, OverflowError) as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
