"""F-06 grades: per-grader, per-slot grades sealed before unblinding, verified offline.

Each grader seals their own grades, one row per scheduled slot, with `eval_cli seal-grades`
before `eval_cli summarize` unblinds. The seal is `grades/<grader_id>.json` (grader id, UTC
seal time, schedule digest, rows), written once and never overwritten, and refused once
`unblinding.json` exists. `summarize` writes `unblinding.json` first: its UTC time and the
SHA-256 of every grade seal present at that moment. verify_grade_seals then shows, offline:

- every seal is bound by digest in the unblinding record (a seal written later, or altered
  after unblinding, is INVALID);
- no seal is stamped after the unblinding time;
- each seal covers every scheduled slot once with the slot's alias;
- the reconciled grades.jsonl covers every scheduled slot once (Run 8 N1: a duplicated row
  is INVALID) and (Run 8 N2) each row equals one whole sealed grade of that slot on alias,
  success, intervened, fault, timed_out and duration_s; a row whose `grader` names a sealed
  grader must equal that grader's row. A field-wise mixture of graders is INVALID. A
  duration_s, where present, is a finite number >= 0.

`summarize` runs the same content checks (unblinding_failures) before it writes
`unblinding.json`, so a refused attempt leaves no record and can be retried once corrected.

What this does NOT show: that two grader ids are two people, that a grader did not see the
assignment file, or that the clock was right. Those are human facts the procedure discloses.
One sealed grader is the design's disclosed solo-lab fallback (`solo_fallback`). An evidence
directory with no seal is read as before and reported LEGACY_UNSEALED, not INVALID; whether a
bundle must carry seals is the owner's choice, not decided here.
"""

from __future__ import annotations

import argparse
import json
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex

GRADES_DIR = "grades"
UNBLINDING = "unblinding.json"
OUTCOME_FIELDS = ("success", "intervened", "fault", "timed_out")
# Run 8 N2: every graded value an outcome is computed from (order is the join key itself).
RECORD_FIELDS = ("alias", *OUTCOME_FIELDS, "duration_s")
INDEPENDENCE = (
    "local ordering and digests only; grader independence and blinding of the graders are "
    "not established by software"
)
_GRADER_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


class GradeSealError(ValueError):
    """A grade seal that cannot be written."""


@dataclass
class GradeSealReport:
    status: str  # SEALED, LEGACY_UNSEALED or INVALID
    failures: list[str] = field(default_factory=list)
    graders: list[str] = field(default_factory=list)
    solo_fallback: bool = False
    independence: str = INDEPENDENCE


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _schedule(evidence_dir: Path) -> list[dict[str, Any]]:
    return json.loads((Path(evidence_dir) / "schedule.json").read_bytes())


def _coverage_failures(schedule: Sequence[Mapping], rows: Sequence[Mapping]) -> list[str]:
    failures = []
    by_order: dict[Any, Mapping] = {}
    for row in rows:
        if row.get("order") in by_order:
            failures.append(f"slot {row.get('order')}: graded more than once")
        by_order[row.get("order")] = row
    for slot in schedule:
        row = by_order.pop(slot["order"], None)
        if row is None:
            failures.append(f"slot {slot['order']:03d}: no grade")
        elif row.get("alias") != slot["alias"]:
            failures.append(f"slot {slot['order']:03d}: alias differs from the schedule")
        elif not all(isinstance(row.get(name), bool) for name in OUTCOME_FIELDS):
            failures.append(f"slot {slot['order']:03d}: {', '.join(OUTCOME_FIELDS)} not boolean")
        elif "duration_s" in row and not _valid_duration(row["duration_s"]):
            failures.append(f"slot {slot['order']:03d}: duration_s not a finite number >= 0")
    failures += [f"slot {order}: not in the schedule" for order in by_order]
    return failures


def _valid_duration(value: Any) -> bool:
    """Run 8 N2: a duration is a finite, non-negative JSON number (a bool is not a number)."""
    number = isinstance(value, int | float) and not isinstance(value, bool)
    return number and math.isfinite(value) and value >= 0


def seal_grades(
    evidence_dir: Path,
    grader_id: str,
    rows: Sequence[Mapping[str, Any]],
    *,
    sealed_at_utc: str | None = None,
) -> Path:
    """Write one grader's sealed grades; refused after unblinding or on an incomplete set."""
    evidence_dir = Path(evidence_dir)
    if not _GRADER_ID.fullmatch(grader_id):
        raise GradeSealError(f"grader id {grader_id!r}: use a short label of [A-Za-z0-9._-]")
    if (evidence_dir / UNBLINDING).exists():
        raise GradeSealError("grades cannot be sealed after unblinding")
    schedule = _schedule(evidence_dir)
    failures = _coverage_failures(schedule, rows)
    if failures:
        raise GradeSealError("; ".join(failures))
    payload = {
        "grader_id": grader_id,
        "sealed_at_utc": sealed_at_utc or _utc_now(),
        "schedule_sha256": sha256_hex((evidence_dir / "schedule.json").read_bytes()),
        "rows": [dict(row) for row in rows],
    }
    path = evidence_dir / GRADES_DIR / f"{grader_id}.json"
    path.parent.mkdir(exist_ok=True)
    with path.open("xb") as handle:  # one seal per grader, never overwritten
        handle.write(canonical_json_bytes(payload) + b"\n")
    return path


def _read_seals(
    evidence_dir: Path, schedule: Sequence[Mapping]
) -> tuple[list[str], list[str], list[dict[Any, Mapping]]]:
    """(failures, grader ids, rows by order) of every seal's own content; no binding checks."""
    schedule_sha256 = sha256_hex((evidence_dir / "schedule.json").read_bytes())
    failures: list[str] = []
    graders: list[str] = []
    sealed_rows: list[dict[Any, Mapping]] = []
    for path in sorted((evidence_dir / GRADES_DIR).glob("*.json")):
        try:
            seal = json.loads(path.read_bytes())
            grader, rows = seal["grader_id"], seal["rows"]
            by_order = {row.get("order"): row for row in rows}
        except (ValueError, KeyError, TypeError, AttributeError):
            failures.append(f"{path.name}: unreadable grade seal")
            continue
        if path.stem != grader:
            failures.append(f"{path.name}: grader id {grader!r} differs from its file name")
        if seal.get("schedule_sha256") != schedule_sha256:
            failures.append(f"{path.name}: sealed against another schedule")
        failures += [f"{path.name}: {f}" for f in _coverage_failures(schedule, rows)]
        graders.append(grader)
        sealed_rows.append(by_order)
    return failures, graders, sealed_rows


def _reconciled_failures(
    schedule: Sequence[Mapping],
    sealed: Sequence[tuple[str, Mapping]],
    rows: Sequence[Mapping],
) -> list[str]:
    """Reconciled rows cover the schedule once each (duplicates refused, sealed or legacy).

    Run 8 N2: with seals, each reconciled row equals one whole sealed grade of its slot on
    every RECORD_FIELDS value, so a field-wise mixture of graders (a record no grader sealed)
    or a changed duration is refused. A row whose `grader` names a sealed grader must equal
    that grader's row. No consensus is computed and no adjudication input is read here."""
    failures = [f"reconciled grades: {f}" for f in _coverage_failures(schedule, rows)]
    if failures or not sealed:
        return failures
    for row in rows:
        named = [(g, seal) for g, seal in sealed if g == row.get("grader")]
        differs = {
            grader: [n for n in RECORD_FIELDS if seal.get(row["order"], {}).get(n) != row.get(n)]
            for grader, seal in (named or sealed)
        }
        if all(differs.values()):
            detail = "; ".join(f"{g}: {', '.join(names)}" for g, names in sorted(differs.items()))
            whose = f"differs from {named[0][0]}'s" if named else "matches no single"
            failures.append(
                f"slot {row['order']:03d}: reconciled record {whose} sealed grade ({detail})"
            )
    return failures


def unblinding_failures(evidence_dir: Path, rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """Run 8 N1: checks `summarize` runs before it writes the one-use unblinding record.

    The reconciled rows must cover the schedule once each; every seal present must be
    readable, its grader's own, against this schedule and complete; and each reconciled
    row must equal one whole sealed grade (Run 8 N2). Nothing is written, so a refused
    attempt can be retried."""
    evidence_dir = Path(evidence_dir)
    schedule = _schedule(evidence_dir)
    failures, graders, sealed_rows = _read_seals(evidence_dir, schedule)
    sealed = list(zip(graders, sealed_rows, strict=True))
    return failures + _reconciled_failures(schedule, sealed, rows)


def record_unblinding(
    evidence_dir: Path,
    *,
    at_utc: str | None = None,
    reconciled_grades_sha256: str | None = None,
) -> Path:
    """Write the unblinding record, binding the digest of every grade seal present now.

    Run 8 N1: `summarize` also binds the SHA-256 of the reconciled grades it validated, so a
    retry after unblinding can only reuse those exact bytes. A record without that key was
    written before Run 8 (or by a direct caller) and binds the seals only."""
    evidence_dir = Path(evidence_dir)
    seals = sorted((evidence_dir / GRADES_DIR).glob("*.json"))
    payload = {
        "unblinded_at_utc": at_utc or _utc_now(),
        "grade_seals": {p.name: sha256_hex(p.read_bytes()) for p in seals},
    }
    if reconciled_grades_sha256 is not None:
        payload["reconciled_grades_sha256"] = reconciled_grades_sha256
    path = evidence_dir / UNBLINDING
    with path.open("xb") as handle:  # unblinding happens once
        handle.write(canonical_json_bytes(payload) + b"\n")
    return path


def verify_grade_seals(
    evidence_dir: Path, reconciled_grades: Path | None = None
) -> GradeSealReport:
    """Offline check of seal digests, seal-before-unblinding order and reconciled grades."""
    evidence_dir = Path(evidence_dir)
    seals = sorted((evidence_dir / GRADES_DIR).glob("*.json"))
    unblinding_path = evidence_dir / UNBLINDING
    unblinding = json.loads(unblinding_path.read_bytes()) if unblinding_path.is_file() else None
    bound = (unblinding or {}).get("grade_seals", {})
    if not seals and not bound:
        return GradeSealReport(status="LEGACY_UNSEALED")
    failures: list[str] = []
    if unblinding is None:
        failures.append(f"grade seals present but no {UNBLINDING}")
    schedule = _schedule(evidence_dir)
    for path in seals:
        content = path.read_bytes()
        if path.name not in bound:
            failures.append(f"{path.name}: not bound by the {UNBLINDING} record (sealed later)")
        elif bound[path.name] != sha256_hex(content):
            failures.append(f"{path.name}: digest differs from the one bound at unblinding")
        try:
            stamped = json.loads(content).get("sealed_at_utc", "")
        except (ValueError, AttributeError):
            continue  # reported as unreadable by _read_seals
        if unblinding is not None and stamped > unblinding.get("unblinded_at_utc", ""):
            failures.append(f"{path.name}: sealed after the unblinding time")
    content_failures, graders, sealed_rows = _read_seals(evidence_dir, schedule)
    failures += content_failures
    failures += [
        f"{name}: bound at unblinding but missing"
        for name in sorted(bound)
        if not (evidence_dir / GRADES_DIR / name).is_file()
    ]
    if reconciled_grades is not None:
        lines = Path(reconciled_grades).read_text(encoding="utf-8").splitlines()
        sealed = list(zip(graders, sealed_rows, strict=True))
        failures += _reconciled_failures(schedule, sealed, [json.loads(x) for x in lines])
    return GradeSealReport(
        status="INVALID" if failures else "SEALED",
        failures=failures,
        graders=sorted(graders),
        solo_fallback=len(graders) == 1,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="grade_seal")
    parser.add_argument("--evidence-dir", required=True)
    parser.add_argument("--grades", help="reconciled grades.jsonl to check against the seals")
    args = parser.parse_args(argv)
    report = verify_grade_seals(Path(args.evidence_dir), args.grades and Path(args.grades))
    print(f"{report.status} graders={len(report.graders)} solo_fallback={report.solo_fallback}")
    for failure in report.failures:
        print(f"  {failure}")
    print(f"  ({report.independence})")
    return 1 if report.status == "INVALID" else 0


if __name__ == "__main__":
    raise SystemExit(main())
