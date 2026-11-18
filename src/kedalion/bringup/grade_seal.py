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
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex, strict_json_loads

GRADES_DIR = "grades"
UNBLINDING = "unblinding.json"
# Run 8 N4: the keys record_unblinding writes; anything else in the record is refused.
UNBLINDING_KEYS = frozenset({"unblinded_at_utc", "grade_seals", "reconciled_grades_sha256"})
OUTCOME_FIELDS = ("success", "intervened", "fault", "timed_out")
# Run 8 N2: every graded value an outcome is computed from (order is the join key itself).
RECORD_FIELDS = ("alias", *OUTCOME_FIELDS, "duration_s")
INDEPENDENCE = (
    "local ordering and digests only; grader independence and blinding of the graders are "
    "not established by software"
)
_GRADER_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_SEAL_NAME = re.compile(rf"{_GRADER_ID.pattern}\.json")
_SHA256 = re.compile(r"[0-9a-f]{64}")
# Run 8 N4: the strict stamp of experiments.spec UtcTimestamp (UTC "Z", optional microseconds).
_UTC_STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?Z")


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


def utc_instant(value: Any) -> datetime | None:
    """Run 8 N4: the instant of a strict UTC stamp, or None (missing, offset, impossible date).

    Stamps are compared as instants, never as strings: "11:00:00.5Z" sorts before "11:00:00Z"
    as text but is later in time."""
    if not isinstance(value, str) or not _UTC_STAMP.fullmatch(value):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _stamp_or_refuse(name: str, value: str) -> str:
    if utc_instant(value) is None:
        raise GradeSealError(f"{name} {value!r}: not a UTC stamp YYYY-MM-DDTHH:MM:SS[.ffffff]Z")
    return value


def _is_order(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def parse_grade_rows(content: bytes) -> list[dict]:
    """Run 8 N4: one strict JSON object per line (no duplicate keys, NaN or Infinity)."""
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError as error:
        raise GradeSealError("grades: not UTF-8") from error
    rows = []
    for number, line in enumerate(text.splitlines(), start=1):
        try:
            row = strict_json_loads(line)
        except ValueError as error:
            raise GradeSealError(f"grades line {number}: not JSON ({error})") from error
        if not isinstance(row, dict):
            raise GradeSealError(f"grades line {number}: not a JSON object")
        rows.append(row)
    return rows


def _schedule(evidence_dir: Path) -> list[dict[str, Any]]:
    try:
        schedule = strict_json_loads((Path(evidence_dir) / "schedule.json").read_bytes())
    except (OSError, ValueError) as error:
        raise GradeSealError("schedule.json: unreadable") from error
    valid = isinstance(schedule, list) and all(
        isinstance(s, dict) and _is_order(s.get("order")) and isinstance(s.get("alias"), str)
        for s in schedule
    )
    if not valid:
        raise GradeSealError("schedule.json: not a list of slots with an integer order and alias")
    return schedule


def _coverage_failures(schedule: Sequence[Mapping], rows: Sequence[Mapping]) -> list[str]:
    failures = []
    by_order: dict[Any, Mapping] = {}
    for number, row in enumerate(rows, start=1):
        if not isinstance(row, Mapping):
            failures.append(f"row {number}: not a JSON object")
            continue
        if not _is_order(row.get("order")):  # Run 8 N4: false is not slot 0
            failures.append(f"row {number}: order {row.get('order')!r} is not an integer")
            continue
        if row.get("order") in by_order:
            failures.append(f"slot {row.get('order')}: graded more than once")
        by_order[row.get("order")] = row
    for slot in schedule:
        row = by_order.pop(slot["order"], None)
        if row is None:
            failures.append(
                f"slot {slot['order']:03d}: no grade (launcher record or grade missing)"
            )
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
    try:
        return number and math.isfinite(value) and value >= 0
    except OverflowError:  # JSON integers can exceed the float range used for durations.
        return False


def _publish_once(path: Path, content: bytes) -> None:
    """Expose complete bytes in one operation. A competing publisher keeps its file."""
    with TemporaryDirectory(prefix=".grading-", dir=path.parent) as stage:
        staged = Path(stage) / "record"
        staged.write_bytes(content)
        path.hardlink_to(staged)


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
    stamp = _stamp_or_refuse(
        "sealed_at_utc", _utc_now() if sealed_at_utc is None else sealed_at_utc
    )
    path = evidence_dir / GRADES_DIR / f"{grader_id}.json"
    already = GradeSealError(f"{grader_id}: already sealed; a grade seal is never overwritten")
    if path.exists():
        raise already
    schedule = _schedule(evidence_dir)
    failures = _coverage_failures(schedule, rows)
    if failures:
        raise GradeSealError("; ".join(failures))
    payload = {
        "grader_id": grader_id,
        "sealed_at_utc": stamp,
        "schedule_sha256": sha256_hex((evidence_dir / "schedule.json").read_bytes()),
        "rows": [dict(row) for row in rows],
    }
    content = canonical_json_bytes(payload) + b"\n"  # NaN/Infinity refused before any write
    path.parent.mkdir(exist_ok=True)
    try:
        _publish_once(path, content)
    except FileExistsError as error:
        raise already from error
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
        try:  # Run 8 N4: strict JSON (no duplicate keys, NaN or Infinity)
            seal = strict_json_loads(path.read_bytes())
            grader, rows = seal["grader_id"], seal["rows"]
            by_order = {row.get("order"): row for row in rows}
        except (ValueError, KeyError, TypeError, AttributeError):
            failures.append(f"{path.name}: unreadable grade seal")
            continue
        if not isinstance(grader, str) or not _GRADER_ID.fullmatch(grader):
            failures.append(f"{path.name}: grader id {grader!r} is not a grader label")
            continue
        if utc_instant(seal.get("sealed_at_utc")) is None:
            failures.append(f"{path.name}: sealed_at_utc missing or not a strict UTC stamp")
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


def _read_unblinding(evidence_dir: Path) -> tuple[dict | None, list[str]]:
    """Run 8 N4: (record or None, failures) of the unblinding record; None when absent.

    The record is strict JSON with only the keys record_unblinding writes, a strict UTC
    unblinding stamp and a mapping of seal file names in grades/ to SHA-256 digests."""
    path = evidence_dir / UNBLINDING
    if not path.is_file():
        return None, []
    try:
        record = strict_json_loads(path.read_bytes())
    except ValueError as error:
        return None, [f"{UNBLINDING}: not strict JSON ({error})"]
    if not isinstance(record, dict):
        return None, [f"{UNBLINDING}: not a JSON object"]
    failures = []
    unexpected = sorted(set(record) - UNBLINDING_KEYS)
    if unexpected:
        failures.append(f"{UNBLINDING}: unexpected keys {', '.join(unexpected)}")
    if utc_instant(record.get("unblinded_at_utc")) is None:
        failures.append(f"{UNBLINDING}: unblinded_at_utc missing or not a strict UTC stamp")
    seals = record.get("grade_seals")
    if not isinstance(seals, dict) or not all(
        _SEAL_NAME.fullmatch(name) and isinstance(digest, str) and _SHA256.fullmatch(digest)
        for name, digest in seals.items()
    ):
        failures.append(f"{UNBLINDING}: grade_seals is not a map of seal file names to SHA-256")
    digest = record.get("reconciled_grades_sha256")
    if "reconciled_grades_sha256" in record and not (
        isinstance(digest, str) and _SHA256.fullmatch(digest)
    ):
        failures.append(f"{UNBLINDING}: reconciled_grades_sha256 is not a SHA-256")
    return record, failures


def unblinding_failures(evidence_dir: Path, rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """Run 8 N1: checks `summarize` runs before it writes the one-use unblinding record.

    The reconciled rows must cover the schedule once each; every seal present must be
    readable, its grader's own, against this schedule and complete; and each reconciled
    row must equal one whole sealed grade (Run 8 N2). Nothing is written, so a refused
    attempt can be retried. Run 8 N4: an existing unblinding record must be well formed."""
    evidence_dir = Path(evidence_dir)
    _, failures = _read_unblinding(evidence_dir)
    schedule = _schedule(evidence_dir)
    seal_failures, graders, sealed_rows = _read_seals(evidence_dir, schedule)
    sealed = list(zip(graders, sealed_rows, strict=True))
    return failures + seal_failures + _reconciled_failures(schedule, sealed, rows)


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
    stamp = _stamp_or_refuse("unblinded_at_utc", _utc_now() if at_utc is None else at_utc)
    seals = sorted((evidence_dir / GRADES_DIR).glob("*.json"))
    payload = {
        "unblinded_at_utc": stamp,
        "grade_seals": {p.name: sha256_hex(p.read_bytes()) for p in seals},
    }
    if reconciled_grades_sha256 is not None:
        payload["reconciled_grades_sha256"] = reconciled_grades_sha256
    path = evidence_dir / UNBLINDING
    _publish_once(path, canonical_json_bytes(payload) + b"\n")
    return path


def verify_grade_seals(
    evidence_dir: Path, reconciled_grades: Path | None = None
) -> GradeSealReport:
    """Offline check of seal digests, seal-before-unblinding order and reconciled grades."""
    evidence_dir = Path(evidence_dir)
    seals = sorted((evidence_dir / GRADES_DIR).glob("*.json"))
    unblinding, failures = _read_unblinding(evidence_dir)  # Run 8 N4: refused, not raised
    digest = (unblinding or {}).get("reconciled_grades_sha256")
    grade_bytes = None
    if digest is not None:
        if reconciled_grades is None:
            failures.append("reconciled_grades_sha256 requires the reconciled grades file")
        else:
            try:
                grade_bytes = Path(reconciled_grades).read_bytes()
            except OSError as error:
                failures.append(f"reconciled grades: {error}")
            else:
                if sha256_hex(grade_bytes) != digest:
                    failures.append("reconciled_grades_sha256 differs from supplied grades")
        if failures:
            return GradeSealReport(status="INVALID", failures=failures)
    bound = (unblinding or {}).get("grade_seals")
    bound = bound if isinstance(bound, dict) else {}
    legacy = not seals and not bound
    if legacy and reconciled_grades is None and not failures:
        return GradeSealReport(status="LEGACY_UNSEALED")
    if seals and unblinding is None and not failures:
        failures.append(f"grade seals present but no {UNBLINDING}")
    try:
        schedule = _schedule(evidence_dir)
    except GradeSealError as error:
        return GradeSealReport(status="INVALID", failures=[*failures, str(error)])
    unblinded = utc_instant((unblinding or {}).get("unblinded_at_utc"))
    for path in seals:
        content = path.read_bytes()
        if path.name not in bound:
            failures.append(f"{path.name}: not bound by the {UNBLINDING} record (sealed later)")
        elif bound[path.name] != sha256_hex(content):
            failures.append(f"{path.name}: digest differs from the one bound at unblinding")
        try:
            stamped = utc_instant(strict_json_loads(content).get("sealed_at_utc"))
        except (ValueError, AttributeError):
            continue  # reported as unreadable by _read_seals
        if stamped is not None and unblinded is not None and stamped > unblinded:
            failures.append(f"{path.name}: sealed after the unblinding time")
    content_failures, graders, sealed_rows = _read_seals(evidence_dir, schedule)
    failures += content_failures
    failures += [
        f"{name}: bound at unblinding but missing"
        for name in sorted(bound)
        if not (evidence_dir / GRADES_DIR / name).is_file()
    ]
    if reconciled_grades is not None:
        try:
            if grade_bytes is None:
                grade_bytes = Path(reconciled_grades).read_bytes()
            rows = parse_grade_rows(grade_bytes)
        except (OSError, GradeSealError) as error:
            failures.append(f"reconciled grades: {error}")
        else:
            sealed = list(zip(graders, sealed_rows, strict=True))
            failures += _reconciled_failures(schedule, sealed, rows)
    return GradeSealReport(
        status="INVALID" if failures else ("LEGACY_UNSEALED" if legacy else "SEALED"),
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
