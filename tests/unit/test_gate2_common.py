from kedalion.gates.gate2_common import (
    ALL_PASSED,
    assemble,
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
