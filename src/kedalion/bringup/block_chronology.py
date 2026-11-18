"""F-06 retrospective A/A and evaluation block comparison on a sealed EVAL_ROLLOUT."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from itertools import pairwise
from pathlib import Path

from kedalion.bringup.evaluation import schedule_failures
from kedalion.bringup.grade_seal import utc_instant
from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import sha256_hex, strict_json_loads
from kedalion.experiments.spec import FrozenSpecMismatch, check_frozen, load_spec
from kedalion.gates.post_session import AARecord, RolloutRecord, SessionHeader


def _lines(path):
    return [strict_json_loads(line) for line in path.read_bytes().splitlines()]


def _stamp(text):
    value = utc_instant(text)
    if value is None:
        raise ValueError("invalid launcher UTC timestamp")
    return value


def _coverage(spec, aa, evaluation):
    expected = {plan.name: list(plan.schedule) for plan in spec.conditions}
    by_condition = {}
    for condition in sorted(set(expected) | {r.condition for r in evaluation}):
        actual = [r.ic_id for r in evaluation if r.condition == condition]
        planned = expected.get(condition, [])
        by_condition[condition] = {
            "expected_slots": len(planned),
            "observed_slots": len(actual),
            "matches_frozen_order": actual == planned,
            "missing_ics": dict(Counter(planned) - Counter(actual)),
            "extra_ics": dict(Counter(actual) - Counter(planned)),
        }
    by_alias = {}
    for alias in ("AA_1", "AA_2"):
        actual = Counter(r.ic_id for r in aa if r.alias == alias)
        planned = None if spec.aa_schedule is None else Counter(spec.aa_schedule)
        by_alias[alias] = {
            "observed_slots": actual.total(),
            "unique_ics": len(actual),
            "expected_slots": None if planned is None else planned.total(),
            "matches_frozen_ics": None if planned is None else actual == planned,
            "missing_ics": None if planned is None else dict(planned - actual),
            "extra_ics": None if planned is None else dict(actual - planned),
        }
    return {"evaluation_by_condition": by_condition, "aa_by_alias": by_alias}


def _source_digests(steps, block):
    result = {}
    for step in steps:
        if step.get("step") != "input" or step.get("block") != block:
            continue
        name = step["file"]
        # The producer prefixes top-level inputs with the original block directory basename.
        if re.fullmatch(r"[^/]+/(?:plan\.json|assignment\.sealed\.json|schedule\.json)", name):
            name = name.split("/")[1]
        elif not re.fullmatch(r"rollouts/slot_[0-9]{3,}\.json", name):
            continue
        if name in result:
            raise ValueError(f"duplicate {block} input binding for {name}")
        result[name] = step["sha256"]
    return result


def _read_source(folder, name, bindings):
    path = folder / name
    if name not in bindings or path.resolve() != path or not path.is_file():
        raise ValueError(f"missing or redirected source or binding for {name}")
    data = path.read_bytes()
    if sha256_hex(data) != bindings.pop(name):
        raise ValueError(f"archive digest mismatch for {name}")
    return strict_json_loads(data)


def _block(block, rows, folder, steps, spec_file_digest):
    starts = [_stamp(r.started_at_utc) for r in rows]
    if any(a > b for a, b in pairwise(starts)):
        raise ValueError(f"{block} starts go backwards in slot order")
    ends = [None] * len(rows)
    condition = criterion = None
    if folder is not None:
        folder = Path(folder).resolve()
        digests = _source_digests(steps, block)
        plan = _read_source(folder, "plan.json", digests)
        sealed = _read_source(folder, "assignment.sealed.json", digests)
        schedule = _read_source(folder, "schedule.json", digests)
        failures = schedule_failures(plan, sealed, schedule)
        if failures or plan["experiment_spec_sha256"] != spec_file_digest:
            raise ValueError(f"{block} frozen plan or schedule binding differs")
        if len(schedule) != len(rows):
            raise ValueError(f"{block} slot count differs from schedule")
        condition = plan["condition"]
        criterion = plan["criterion"]
        aliases = sorted(sealed)
        if block == "aa" and (
            len(aliases) != 2 or len({sealed[a]["sha256"] for a in aliases}) != 1
        ):
            raise ValueError("A/A assignment requires two aliases for one recorded digest")
        for i, (slot, row) in enumerate(zip(schedule, rows, strict=True)):
            record = _read_source(folder, f"rollouts/slot_{i:03d}.json", digests)
            alias = slot["alias"]
            projected_alias = f"AA_{aliases.index(alias) + 1}" if block == "aa" else alias
            if not (
                type(record["order"]) is int
                and record["order"] == slot["order"] == i
                and record["alias"] == alias
                and row.alias == projected_alias
                and record["ic_id"] == slot["ic_id"] == row.ic_id
                and record["started_at_utc"] == row.started_at_utc
                and record["checkpoint_sha256"] == sealed[alias]["sha256"] == row.checkpoint_digest
                and (block == "aa" or row.condition == condition)
            ):
                raise ValueError(f"{block} slot {i} differs from bound source, plan or assignment")
            if record.get("ended_at_utc") is not None:
                ends[i] = _stamp(record["ended_at_utc"])
                if ends[i] < starts[i]:
                    raise ValueError(f"{block} slot {i} ends before it starts")
        if digests:
            raise ValueError(f"{block} has extra source bindings")
    return (
        starts,
        ends,
        {
            "condition": condition,
            "criterion": criterion,
            "slots": len(rows),
            "raw_sources_verified": folder is not None,
            "launcher_ends": sum(t is not None for t in ends),
            "missing_end_slots": [i for i, t in enumerate(ends) if t is None],
            "observed_checkpoint_digests": sorted({r.checkpoint_digest for r in rows}),
        },
    )


def _utc(value):
    return None if value is None else value.isoformat().replace("+00:00", "Z")


def _boundary(aa_starts, aa_ends, stage_starts, stage_ends):
    first = min(stage_starts, default=None)
    known = [t for t in aa_ends if t is not None]
    latest = max(known, default=None)
    status = "UNKNOWN"
    if aa_starts and first is not None:
        if max(aa_starts) > first or (latest is not None and latest > first):
            status = "AA_EXTENDS_INTO_OR_PAST_STAGE"
        elif len(known) == len(aa_starts):
            status = "TIED_AT_RECORDED_RESOLUTION" if latest == first else "AA_ENDED_BEFORE_STAGE"
    overlap, unknown = [], 0
    for i, (a, end_a) in enumerate(zip(aa_starts, aa_ends, strict=True)):
        for j, (b, end_b) in enumerate(zip(stage_starts, stage_ends, strict=True)):
            if end_a is None or end_b is None:
                unknown += 1
            elif max(a, b) < min(end_a, end_b):
                overlap.append({"aa_slot": i, "evaluation_slot": j})
    return {
        "status": status,
        "latest_known_aa_end_utc": _utc(latest),
        "first_stage_start_utc": _utc(first),
        "observed_overlapping_pairs": overlap,
        "unknown_interval_pairs": unknown,
    }


def chronology_report(
    bundle: Path, aa_evidence_dir: Path | None = None, evidence_dir: Path | None = None
) -> dict:
    """Report recorded launcher wall-clock ordering and frozen extent without changing evidence."""
    bundle = Path(bundle)
    problems = verify_bundle(bundle)
    if problems:
        raise ValueError(f"bundle integrity: {problems[0]}")
    header = SessionHeader.model_validate(strict_json_loads((bundle / "session.json").read_bytes()))
    spec_path = bundle / "eval_spec.json"
    spec = load_spec(spec_path)
    if check_frozen(spec, spec_path) != header.spec_digest:
        raise ValueError("session spec digest differs from frozen spec")
    spec_sha = sha256_hex(spec_path.read_bytes())
    steps = _lines(bundle / "steps.jsonl")
    if [s["sha256"] for s in steps if s.get("step") == "input" and s.get("block") == "spec"] != [
        spec_sha
    ]:
        raise ValueError("spec input binding differs from bundled bytes")
    aa = [AARecord.model_validate(x) for x in _lines(bundle / "aa_block.jsonl")]
    evaluation = [RolloutRecord.model_validate(x) for x in _lines(bundle / "rollouts.jsonl")]
    if [r.episode_ix for r in evaluation] != list(range(len(evaluation))):
        raise ValueError("evaluation rows differ from episode index order")
    a0, a1, aa_summary = _block("aa", aa, aa_evidence_dir, steps, spec_sha)
    b0, b1, stage_summary = _block("evaluation", evaluation, evidence_dir, steps, spec_sha)
    return {
        "schema_id": "kedalion.block-chronology.v1",
        "scope": "reported launcher host UTC and checkpoint digests",
        "manifest_sha256": sha256_hex((bundle / "manifest.json").read_bytes()),
        "experiment_spec_digest": spec.digest(),
        "identified_as_aa_then_stage_a_blocks": (
            (
                aa_summary["criterion"] == "block1-07-aa-floor"
                and stage_summary["criterion"] == "block1-08-stage-a-id"
                and stage_summary["condition"] == "ID"
            )
            if aa_evidence_dir is not None and evidence_dir is not None
            else None
        ),
        "blocks": {"aa": aa_summary, "evaluation": stage_summary},
        "coverage": _coverage(spec, aa, evaluation),
        "chronology": _boundary(a0, a1, b0, b1),
        "checkpoint": {
            "digest": spec.checkpoint_digest,
            "all_reported_match_spec": (
                all(row.checkpoint_digest == spec.checkpoint_digest for row in [*aa, *evaluation])
                if evaluation and {r.alias for r in aa} == {"AA_1", "AA_2"}
                else None
            ),
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--aa-evidence-dir", type=Path)
    parser.add_argument("--evidence-dir", type=Path)
    args = parser.parse_args(argv)
    try:
        result = chronology_report(args.bundle, args.aa_evidence_dir, args.evidence_dir)
    except (OSError, ValueError, TypeError, KeyError, FrozenSpecMismatch) as error:
        print(f"cannot read bound chronology evidence: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
