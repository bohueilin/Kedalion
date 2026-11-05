import pytest
from pydantic import ValidationError

from kedalion.gates.verdicts import Finding, Gate1Verdict, Gate2Verdict, Severity


def test_gate1_vocabulary_matches_hermes_release_gate() -> None:
    assert [v.value for v in Gate1Verdict] == [
        "PASS",
        "CONDITIONAL",
        "HOLD",
        "INVALID_EVIDENCE",
    ]


def test_gate2_vocabulary_matches_hephaestus() -> None:
    assert [v.value for v in Gate2Verdict] == [
        "PROVEN",
        "NOT_PROVEN",
        "CONDITIONAL",
        "INVALID_EVIDENCE",
    ]


def test_severity_values_match_hermes() -> None:
    assert [s.value for s in Severity] == ["INFO", "WARNING", "ERROR", "CRITICAL"]


def test_finding_is_frozen_and_dumps_plain_strings() -> None:
    finding = Finding(id="evidence.integrity", severity=Severity.CRITICAL, message="changed:a.json")
    assert finding.model_dump(mode="json") == {
        "id": "evidence.integrity",
        "severity": "CRITICAL",
        "message": "changed:a.json",
    }
    with pytest.raises(ValidationError):
        finding.message = "edited"  # type: ignore[misc]


@pytest.mark.parametrize("bad_id", ["", "Evidence", "evidence..integrity", "evidence integrity"])
def test_finding_rejects_malformed_ids(bad_id: str) -> None:
    with pytest.raises(ValidationError):
        Finding(id=bad_id, severity=Severity.INFO, message="x")
