"""Gate 1 verdict assembly: INVALID_EVIDENCE prevails, nothing compensates."""

import pytest

from kedalion.gates.episode_qa import Gate1Result, verdict_from_findings
from kedalion.gates.verdicts import Finding, Gate1Verdict


def test_shared_vocabulary_matches_the_brief():
    assert [v.value for v in Gate1Verdict] == [
        "PASS",
        "CONDITIONAL",
        "HOLD",
        "INVALID_EVIDENCE",
    ]
    assert Finding(id="a", severity="INFO", message="b").severity == "INFO"


@pytest.mark.parametrize(
    ("severities", "expected"),
    [
        ((), Gate1Verdict.PASS),
        (("INFO",), Gate1Verdict.PASS),
        (("WARNING", "INFO"), Gate1Verdict.CONDITIONAL),
        (("WARNING", "ERROR"), Gate1Verdict.HOLD),
        (("ERROR", "CRITICAL", "WARNING"), Gate1Verdict.INVALID_EVIDENCE),
    ],
)
def test_invalid_evidence_prevails_and_nothing_compensates(severities, expected):
    findings = [Finding(id="x", severity=s, message="m") for s in severities]
    assert verdict_from_findings(findings) == expected


def test_only_pass_and_conditional_are_admitted():
    admitted = {v for v in Gate1Verdict if Gate1Result(verdict=v, findings=()).admitted}
    assert admitted == {Gate1Verdict.PASS, Gate1Verdict.CONDITIONAL}
