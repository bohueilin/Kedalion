"""Blinded evaluation launcher (appendix Table 7c) for the A/A pilot and Stage A.

  schedule  --plan P --evidence-dir E      seal the alias assignment, print the alias schedule
  run       --evidence-dir E --slot K ...  launch one supervised rollout, output to a log only
  summarize --evidence-dir E --grades G    unblind after grading, k/n + Wilson, exit record

The launch plan (JSON, written at preregistration next to the frozen ExperimentSpec) holds:
experiment_spec, experiment_spec_sha256, condition, task, ic_ids, n_per_alias, schedule_seed,
alias_seed, checkpoints [{path, sha256}], repo_id, dataset_root, fps, episode_time_s, criterion.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
from pathlib import Path

from kedalion.bringup.config import Block1Config
from kedalion.bringup.evaluation import (
    Outcome,
    assign_aliases,
    draw_schedule,
    stage_summary,
)
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex

SEALED = "assignment.sealed.json"


def _write(path: Path, payload: object) -> None:
    path.write_bytes(canonical_json_bytes(payload) + b"\n")


def schedule(args: argparse.Namespace) -> int:
    plan = json.loads(Path(args.plan).read_bytes())
    evidence = Path(args.evidence_dir)
    evidence.mkdir(parents=True, exist_ok=False)
    digests = [c["sha256"] for c in plan["checkpoints"]]
    aliases = assign_aliases(digests, plan["alias_seed"])
    paths = {c["sha256"]: c["path"] for c in plan["checkpoints"]}
    slots = draw_schedule(
        plan["ic_ids"], sorted(aliases), plan["n_per_alias"], plan["schedule_seed"]
    )
    _write(evidence / "plan.json", plan)
    _write(evidence / SEALED, {a: {"sha256": d, "path": paths[d]} for a, d in aliases.items()})
    _write(evidence / "schedule.json", [dataclasses.asdict(s) for s in slots])
    for slot in slots:
        print(f"{slot.order:03d} bundle {slot.bundle:02d} {slot.ic_id} {slot.alias}")
    return 0


def summarize(args: argparse.Namespace) -> int:
    root, evidence = Path(args.root), Path(args.evidence_dir)
    cfg = Block1Config.from_yaml(root / "configs/bringup/block1.yaml").stage_a
    plan = json.loads((evidence / "plan.json").read_bytes())
    grades = [
        json.loads(line) for line in Path(args.grades).read_text(encoding="utf-8").splitlines()
    ]
    outcomes = [
        Outcome(g["order"], g["alias"], g["success"], g["intervened"], g["fault"], g["timed_out"])
        for g in grades
    ]
    sealed = json.loads((evidence / SEALED).read_bytes())
    summaries = {
        alias: stage_summary([o for o in outcomes if o.alias == alias], plan["n_per_alias"])
        | {"checkpoint_sha256": sealed[alias]["sha256"]}
        for alias in sorted(sealed)
    }
    archive = evidence.parent / f"{evidence.name}-sealed"
    seal_measurement(
        archive,
        {
            "plan.json": plan,
            "assignment.json": sealed,
            "schedule.json": json.loads((evidence / "schedule.json").read_bytes()),
            "grades.json": grades,
            "summary.json": summaries,
            "grades_sha256.json": {"sha256": sha256_hex(Path(args.grades).read_bytes())},
        },
    )
    for alias, summary in summaries.items():
        low, high = summary["wilson95"]
        print(
            f"{alias}: {summary['k']}/{summary['n']} (Wilson 95 % {low:.3f}-{high:.3f}), "
            f"{plan['condition']}, checkpoint {summary['checkpoint_sha256'][:12]}"
        )
    if plan["criterion"] == "block1-07-aa-floor":
        rates = [s["k"] / s["n"] for s in summaries.values()]
        fields = {
            "threshold": "TBD-measure",
            "comparator": "record",
            "unit": "rate difference",
            "label": "TBD-measure appendix Table 7b A/A noise floor",
            "measured_value": abs(rates[0] - rates[1]),
        }
    else:
        candidate = next(iter(summaries.values()))
        fields = {
            "threshold": float(cfg.stage_c_entry_k),
            "comparator": ">=",
            "unit": f"successes of {candidate['n']}",
            "label": "computed appendix Table 7e Stage C entry rule",
            "measured_value": float(candidate["k"]),
        }
    record, path = record_measurement(
        root, archive, criterion=plan["criterion"], run_id=args.run_id, **fields
    )
    print(f"{record.outcome} {path.relative_to(root).as_posix()}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="eval_cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("schedule")
    s.add_argument("--plan", required=True)
    s.add_argument("--evidence-dir", required=True)
    s.set_defaults(func=schedule)
    m = sub.add_parser("summarize")
    m.add_argument("--evidence-dir", required=True)
    m.add_argument("--grades", required=True)
    m.add_argument("--run-id", required=True)
    m.add_argument("--root", default=".")
    m.set_defaults(func=summarize)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
