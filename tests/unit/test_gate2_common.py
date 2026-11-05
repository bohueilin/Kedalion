from pathlib import Path

import pytest
from pydantic import BaseModel, ConfigDict

from kedalion.gates.gate2_common import (
    ALL_PASSED,
    InvalidEvidence,
    assemble,
    read_jsonl,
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
