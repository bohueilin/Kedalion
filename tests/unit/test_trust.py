import pytest
from pydantic import ValidationError

from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.evidence.trust import HwSession, NotIssued, TrustState

SESSION = {
    "kind": "HW_SESSION",
    "issued_by": "owner",
    "operator": "operator-1",
    "supervising_human": "supervisor-1",
    "issued_at": "2026-11-04T10:00:00Z",
    "expires_at": "2026-11-04T12:00:00Z",
    "task": "task1-handover",
    "ic_set": ["ic-01", "ic-02"],
    "checkpoint_digest": "a" * 64,
}


def _state(**fields):
    base = {
        "gate_verdict": "PROVEN",
        "evidence_integrity": "INTERNALLY_CONSISTENT",
        "scope": "SIMULATION_ONLY",
    }
    return TrustState.model_validate_json(canonical_json_bytes({**base, **fields}))


def test_field_order_is_table_8f_order():
    assert list(TrustState.model_fields) == [
        "gate_verdict",
        "evidence_integrity",
        "authenticity",
        "authorization",
        "deployment_permission",
        "scope",
        "authoritative_status",
    ]


def test_a_verdict_never_issues_authorization():
    state = _state()
    assert state.authorization == NotIssued()
    assert state.deployment_permission == "NONE"
    assert state.authenticity == "NOT_AUTHENTICATED"
    assert state.authoritative_status == "NOT_DEFINED"


def test_hardware_scope_requires_a_human_issued_session():
    with pytest.raises(ValidationError, match="requires an HW_SESSION"):
        _state(scope="HW_LAB_SUPERVISED")
    state = _state(scope="HW_LAB_SUPERVISED", authorization=SESSION)
    assert isinstance(state.authorization, HwSession)
    assert state.authorization.ic_set == ("ic-01", "ic-02")


def test_a_session_cannot_label_simulation_evidence():
    with pytest.raises(ValidationError, match="requires an HW_SESSION"):
        _state(authorization=SESSION)


def test_authorization_never_upgrades_unverified_evidence():
    with pytest.raises(ValidationError, match="only INVALID_EVIDENCE"):
        _state(
            evidence_integrity="UNVERIFIED",
            scope="HW_LAB_SUPERVISED",
            authorization=SESSION,
        )
    state = _state(gate_verdict="INVALID_EVIDENCE", evidence_integrity="INVALID_EVIDENCE")
    assert state.gate_verdict == "INVALID_EVIDENCE"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("deployment_permission", "LIMITED"),
        ("authenticity", "AUTHENTICATED"),
        ("authoritative_status", "OFFICIAL"),
        ("scope", "PRODUCTION"),
        ("gate_verdict", "PASS"),
    ],
)
def test_constants_and_vocabularies_are_closed(field, value):
    with pytest.raises(ValidationError):
        _state(**{field: value})


def test_session_must_expire_after_it_is_issued():
    with pytest.raises(ValidationError, match="expires_at must be later"):
        _state(
            scope="HW_LAB_SUPERVISED",
            authorization={**SESSION, "expires_at": SESSION["issued_at"]},
        )


def test_state_is_frozen_and_round_trips_through_canonical_json():
    state = _state(scope="HW_LAB_SUPERVISED", authorization=SESSION)
    with pytest.raises(ValidationError):
        state.scope = "SIMULATION_ONLY"
    stored = canonical_json_bytes(state.model_dump(mode="json"))
    assert TrustState.model_validate_json(stored) == state
