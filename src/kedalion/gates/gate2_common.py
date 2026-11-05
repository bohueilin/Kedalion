"""Shared Gate 2 machinery: result model, verdict precedence, strict evidence readers.

Precedence follows Hephaestus@73b3111 DESIGN.md:104-107 and Hermes@5c44823
src/hermes/gates/release.py:384-447: INVALID_EVIDENCE first, then any hard failure (NOT_PROVEN),
then any open soft finding (CONDITIONAL), else PROVEN. Soft results never compensate a hard one.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.verdicts import Finding, Gate2Verdict, Severity

VERDICT_FILE = "verdict.json"
ALL_PASSED = "all_criteria_passed"  # Hephaestus driving-finding literal for PROVEN

_PRECEDENCE = (
    (Severity.CRITICAL, Gate2Verdict.INVALID_EVIDENCE),
    (Severity.ERROR, Gate2Verdict.NOT_PROVEN),
    (Severity.WARNING, Gate2Verdict.CONDITIONAL),
)

GateName = Literal["promotion", "post_session"]
Body = Callable[[Path], tuple[list[Finding], dict[str, Any]]]


class Gate2Result(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    gate: GateName
    verdict: Gate2Verdict
    driving_finding: str
    findings: tuple[Finding, ...]
    measurements: dict[str, Any]

    def to_json_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


class InvalidEvidence(Exception):
    """Ends an evaluation early with one CRITICAL finding."""

    def __init__(self, finding_id: str, message: str) -> None:
        super().__init__(message)
        self.finding = Finding(id=finding_id, severity=Severity.CRITICAL, message=message)


def assemble(
    gate: GateName, findings: Sequence[Finding], measurements: dict[str, Any]
) -> Gate2Result:
    """Non-compensatory verdict: the first finding of the highest-ranked severity drives it."""
    for severity, verdict in _PRECEDENCE:
        for finding in findings:
            if finding.severity is severity:
                return Gate2Result(
                    gate=gate,
                    verdict=verdict,
                    driving_finding=finding.id,
                    findings=tuple(findings),
                    measurements=measurements,
                )
    return Gate2Result(
        gate=gate,
        verdict=Gate2Verdict.PROVEN,
        driving_finding=ALL_PASSED,
        findings=tuple(findings),
        measurements=measurements,
    )


def _short(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        first = exc.errors()[0]
        location = ".".join(str(part) for part in first["loc"]) or "<root>"
        return f"{location}: {first['msg']}"
    return type(exc).__name__


def read_json[M: BaseModel](bundle_dir: Path, name: str, model: type[M]) -> M:
    try:
        return model.model_validate_json((bundle_dir / name).read_bytes())
    except (OSError, ValueError) as exc:
        raise InvalidEvidence("evidence.parse", f"{name}: {_short(exc)}") from exc


def read_jsonl[M: BaseModel](bundle_dir: Path, name: str, model: type[M]) -> list[M]:
    try:
        lines = (bundle_dir / name).read_bytes().split(b"\n")
    except OSError as exc:
        raise InvalidEvidence("evidence.parse", f"{name}: {_short(exc)}") from exc
    if lines[-1] == b"":
        lines.pop()
    records: list[M] = []
    for number, line in enumerate(lines, start=1):
        try:
            records.append(model.model_validate_json(line))
        except ValueError as exc:
            raise InvalidEvidence("evidence.parse", f"{name} line {number}: {_short(exc)}") from exc
    return records


def _regate_stored_verdict(bundle_dir: Path, fresh: Gate2Result) -> Gate2Result:
    """Offline re-gate (Hephaestus gate.py:136-151): a stored verdict must equal the fresh one."""
    path = bundle_dir / VERDICT_FILE
    if not path.is_file():
        return fresh
    try:
        stored = canonical_json_bytes(json.loads(path.read_bytes()))
    except (OSError, ValueError):
        stored = b""
    if stored == canonical_json_bytes(fresh.to_json_dict()):
        return fresh
    message = (
        f"stored {VERDICT_FILE} differs from the fresh evaluation "
        f"{fresh.verdict}/{fresh.driving_finding}"
    )
    return assemble(
        fresh.gate,
        [Finding(id="bundle.verdict", severity=Severity.CRITICAL, message=message)],
        {},
    )


def run_gate(gate: GateName, bundle_dir: Path, required: Sequence[str], body: Body) -> Gate2Result:
    """Integrity, then topology, then the gate body; then the stored-verdict re-gate."""
    mismatches = verify_bundle(bundle_dir)
    if mismatches:
        return assemble(
            gate,
            [InvalidEvidence("evidence.integrity", "; ".join(mismatches)).finding],
            {},
        )
    missing = [name for name in required if not (bundle_dir / name).is_file()]
    if missing:
        finding = InvalidEvidence(
            "evidence.topology", "missing required file(s): " + ", ".join(missing)
        )
        return assemble(gate, [finding.finding], {})
    try:
        findings, measurements = body(bundle_dir)
    except InvalidEvidence as exc:
        findings, measurements = [exc.finding], {}
    return _regate_stored_verdict(bundle_dir, assemble(gate, findings, measurements))
