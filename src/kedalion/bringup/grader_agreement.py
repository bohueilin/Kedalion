"""Report pairwise agreement on the first sealed binary grades in one evaluation block."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

from kedalion.bringup.grade_seal import (
    GRADES_DIR,
    OUTCOME_FIELDS,
    UNBLINDING,
    GradeSealReport,
    verify_grade_seals,
)
from kedalion.evidence.canonical import sha256_hex, strict_json_loads
from kedalion.stats import wilson_interval


def _statistic(votes: list[tuple[bool, bool]]) -> dict:
    cells = Counter(votes)
    ff, ft, tf, tt = (
        cells[k] for k in ((False, False), (False, True), (True, False), (True, True))
    )
    n, agree = len(votes), ff + tt
    # Chance agreement under the two observed marginals. Keeping the numerator
    # integer preserves the distinction between a very rare label and no variation.
    expected = (ff + ft) * (ff + tf) + (tf + tt) * (ft + tt)
    denominator = n * n - expected
    return {
        "counts": {"false_false": ff, "false_true": ft, "true_false": tf, "true_true": tt},
        "agree": agree,
        "n": n,
        "agreement_percent": 100 * agree / n if n else None,
        "agreement_wilson95": wilson_interval(agree, n) if n else None,
        "expected_agreement": expected / (n * n) if n else None,
        "cohen_kappa": (n * agree - expected) / denominator if denominator else None,
        "kappa_unavailable": None
        if denominator
        else ("constant_identical_labels" if n else "zero_slots"),
    }


def _pair_fields(left, right, orders):
    return {
        field: _statistic([(left[k][field], right[k][field]) for k in orders])
        for field in OUTCOME_FIELDS
    }


def _snapshot(block: Path, grades: Path | None, destination: Path) -> dict[str, bytes]:
    # Verify and measure the same bytes, including a possibly external reconciliation.
    # Do not copy assignments, video, launch plans or unrelated private session fields.
    paths = {"schedule.json": block / "schedule.json"}
    if (block / UNBLINDING).exists():
        paths[UNBLINDING] = block / UNBLINDING
    if grades is not None or (block / "grades.jsonl").exists():
        paths["grades.jsonl"] = grades if grades is not None else block / "grades.jsonl"
    for seal in (block / GRADES_DIR).glob("*.json"):
        paths[f"{GRADES_DIR}/{seal.name}"] = seal
    files = {}
    for name, path in paths.items():
        if not path.is_file():
            raise ValueError(f"{name} is missing or is not a regular file for this grading block")
        files[name] = path.read_bytes()
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(files[name])
    return files


def verified_grading_inputs(
    evidence_dir: Path, reconciled_grades: Path | None = None
) -> tuple[dict[str, bytes], GradeSealReport]:
    """Snapshot and verify the same bytes for the reporting-only grading consumers."""
    with TemporaryDirectory(prefix="grader-agreement-") as tmp:
        checked = Path(tmp)
        files = _snapshot(evidence_dir, reconciled_grades, checked)
        reconciled = checked / "grades.jsonl" if "grades.jsonl" in files else None
        proof = verify_grade_seals(checked, reconciled)
    if proof.status == "INVALID":
        raise ValueError("; ".join(proof.failures))
    return files, proof


def grader_agreement(evidence_dir: Path, reconciled_grades: Path | None = None) -> dict:
    """Verify this block's seal set and group only individual first votes by slot order."""
    files, proof = verified_grading_inputs(evidence_dir, reconciled_grades)
    # LEGACY_UNSEALED with no grades file can precede the verifier's schedule checks.
    schedule = strict_json_loads(files["schedule.json"])
    if not isinstance(schedule, list):
        raise ValueError("schedule must be a list")
    aliases = {}
    for slot in schedule:
        if (
            not isinstance(slot, dict)
            or type(slot.get("order")) is not int
            or not isinstance(slot.get("alias"), str)
        ):
            raise ValueError("expected a scheduled slot with order and alias")
        if slot["order"] in aliases:
            raise ValueError("duplicate order in schedule")
        aliases[slot["order"]] = slot["alias"]
    by_alias = defaultdict(list)
    for order, alias in aliases.items():
        by_alias[alias].append(order)

    individual = {}
    for grader in proof.graders:
        rows = strict_json_loads(files[f"{GRADES_DIR}/{grader}.json"])["rows"]
        if any("grader" in row and row["grader"] != grader for row in rows):
            raise ValueError(f"individual row names a different grader from its seal {grader}")
        individual[grader] = {row["order"]: row for row in rows}
    pairs = []
    for a, b in combinations(proof.graders, 2):
        left, right = individual[a], individual[b]
        pairs.append(
            {
                "graders": [a, b],
                "all_slots": _pair_fields(left, right, aliases),
                "by_alias": {
                    key: _pair_fields(left, right, orders)
                    for key, orders in sorted(by_alias.items())
                },
            }
        )
    status = (
        "REPORTED" if pairs else ("SOLO_FALLBACK" if proof.solo_fallback else "LEGACY_UNSEALED")
    )
    return {
        "schema_id": "kedalion.grader-agreement.v1",
        "status": status,
        "seal_status": proof.status,
        "independence": proof.independence,
        "scheduled_slots": len(aliases),
        "graders": proof.graders,
        "pairs": pairs,
        "sources_sha256": {key: sha256_hex(data) for key, data in sorted(files.items())},
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--evidence-dir", type=Path, required=True, help="one scheduled A/A or evaluation block"
    )
    parser.add_argument(
        "--grades",
        type=Path,
        help="validated reconciled grades if stored outside the block directory",
    )
    args = parser.parse_args(argv)
    try:
        result = grader_agreement(args.evidence_dir, args.grades)
    except (OSError, ValueError) as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
