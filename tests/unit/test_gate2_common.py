import json
from pathlib import Path

import pytest
from pydantic import BaseModel, ConfigDict

from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.gate2_common import (
    ALL_PASSED,
    InvalidEvidence,
    assemble,
    read_jsonl,
    run_gate,
)
from kedalion.gates.verdicts import Finding, Gate2Verdict, Severity


def _f(fid: str, severity: Severity) -> Finding:
    return Finding(id=fid, severity=severity, message=fid)


def test_invalid_evidence_beats_hard_and_soft() -> None:
    findings = [
        _f("soft.a", Severity.WARNING),
        _f("hard.a", Severity.ERROR),
        _f("bad.a", Severity.CRITICAL),
    ]
    result = assemble("promotion", findings, {})
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.INVALID_EVIDENCE,
        "bad.a",
    )


def test_hard_beats_soft_and_first_hard_drives() -> None:
    findings = [
        _f("soft.a", Severity.WARNING),
        _f("hard.a", Severity.ERROR),
        _f("hard.b", Severity.ERROR),
    ]
    result = assemble("promotion", findings, {})
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.NOT_PROVEN,
        "hard.a",
    )


def test_soft_only_is_conditional() -> None:
    result = assemble(
        "post_session",
        [_f("info.a", Severity.INFO), _f("soft.a", Severity.WARNING)],
        {},
    )
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.CONDITIONAL,
        "soft.a",
    )


def test_info_only_is_proven() -> None:
    result = assemble("post_session", [_f("info.a", Severity.INFO)], {"n": 1})
    assert (result.verdict, result.driving_finding) == (Gate2Verdict.PROVEN, ALL_PASSED)
    assert result.to_json_dict()["findings"] == [
        {"id": "info.a", "severity": "INFO", "message": "info.a"}
    ]


class _Row(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)
    x: int
    ok: bool


def test_read_jsonl_parses_strict_rows(tmp_path: Path) -> None:
    (tmp_path / "rows.jsonl").write_bytes(b'{"ok":true,"x":1}\n{"ok":false,"x":2}\n')
    assert [r.x for r in read_jsonl(tmp_path, "rows.jsonl", _Row)] == [1, 2]


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        (
            b'{"ok":true,"x":1}\n{"ok":true,"x":1.0}\n',
            "rows.jsonl line 2: x: Input should be a valid integer",
        ),
        (b'{"ok":1,"x":1}\n', "rows.jsonl line 1: ok: Input should be a valid boolean"),
        (b'{"ok":true,"x":1}\n\n{"ok":true,"x":2}\n', "rows.jsonl line 2"),
    ],
)
def test_read_jsonl_rejects_loose_rows(tmp_path: Path, payload: bytes, message: str) -> None:
    (tmp_path / "rows.jsonl").write_bytes(payload)
    with pytest.raises(InvalidEvidence, match=message) as caught:
        read_jsonl(tmp_path, "rows.jsonl", _Row)
    assert caught.value.finding.id == "evidence.parse"
    assert caught.value.finding.severity is Severity.CRITICAL


def _body(_: Path) -> tuple[list[Finding], dict]:
    return [], {"checked": True}


def _bundle(tmp_path: Path) -> Path:
    (tmp_path / "data.json").write_bytes(b'{"a":1}\n')
    write_manifest(tmp_path)
    write_sha256sums(tmp_path)
    return tmp_path


def test_run_gate_reports_integrity_first(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path)
    (bundle / "data.json").write_bytes(b'{"a":2}\n')
    result = run_gate("promotion", bundle, ["data.json"], _body)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.INVALID_EVIDENCE,
        "evidence.integrity",
    )
    assert "changed:data.json" in result.findings[0].message


def test_run_gate_reports_missing_required_files(tmp_path: Path) -> None:
    result = run_gate("promotion", _bundle(tmp_path), ["data.json", "ticks.jsonl"], _body)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.INVALID_EVIDENCE,
        "evidence.topology",
    )
    assert result.findings[0].message == "missing required file(s): ticks.jsonl"


def test_run_gate_turns_body_invalid_evidence_into_a_verdict(tmp_path: Path) -> None:
    def body(_: Path) -> tuple[list[Finding], dict]:
        raise InvalidEvidence("spec.digest", "mismatch")

    result = run_gate("post_session", _bundle(tmp_path), ["data.json"], body)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.INVALID_EVIDENCE,
        "spec.digest",
    )


def test_matching_stored_verdict_passes_and_forged_one_is_invalid(
    tmp_path: Path,
) -> None:
    bundle = _bundle(tmp_path)
    fresh = run_gate("promotion", bundle, ["data.json"], _body)
    assert fresh.verdict is Gate2Verdict.PROVEN
    (bundle / "verdict.json").write_bytes(canonical_json_bytes(fresh.to_json_dict()) + b"\n")
    write_manifest(bundle)
    write_sha256sums(bundle)
    assert run_gate("promotion", bundle, ["data.json"], _body) == fresh
    forged = dict(fresh.to_json_dict(), verdict="CONDITIONAL")
    (bundle / "verdict.json").write_text(json.dumps(forged), encoding="utf-8")
    write_manifest(bundle)
    write_sha256sums(bundle)
    result = run_gate("promotion", bundle, ["data.json"], _body)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.INVALID_EVIDENCE,
        "bundle.verdict",
    )
