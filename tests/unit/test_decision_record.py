from pathlib import Path

import pytest
from pydantic import ValidationError

from kedalion.evidence.bundle import MANIFEST
from kedalion.evidence.canonical import sha256_hex
from kedalion.evidence.scope import EVIDENCE_BOUNDARY
from kedalion.experiments.decision import (
    SINGLE_SEED_LIMITATION,
    DecisionRecord,
    build_decision_record,
    claim_sentence,
)
from kedalion.experiments.spec import REQUIRED_LABELS
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    POST_SESSION_PLANTED,
    build_post_session_bundle,
    fixture_spec,
)
from kedalion.gates.post_session import evaluate_post_session
from kedalion.gates.verdicts import Gate2Verdict

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"
THRESHOLDS = Gate2Thresholds.from_yaml(CONFIG)


def _record(tmp_path: Path, planted_name: str | None = None) -> DecisionRecord:
    planted = next((p for p in POST_SESSION_PLANTED if p.name == planted_name), None)
    bundle = build_post_session_bundle(tmp_path, THRESHOLDS, planted)
    result = evaluate_post_session(bundle, THRESHOLDS)
    manifest_sha = sha256_hex((bundle / MANIFEST).read_bytes())
    return build_decision_record(fixture_spec(THRESHOLDS), result, manifest_sha)


def test_clean_record_states_the_design_claim(tmp_path: Path) -> None:
    record = _record(tmp_path)
    spec = fixture_spec(THRESHOLDS)
    assert record.gate_verdict is Gate2Verdict.PROVEN
    assert record.deployment_permission == "NONE"
    assert record.labels == REQUIRED_LABELS
    assert SINGLE_SEED_LIMITATION in record.limitations
    assert EVIDENCE_BOUNDARY in record.limitations
    assert [c.condition for c in record.exploratory] == ["OOD-L"]
    assert claim_sentence(record) == (
        f"Under ExperimentSpec {spec.digest()}, checkpoint {spec.checkpoint_digest}, "
        "27/30 ID rollouts succeeded (Wilson 95 % 74.4–96.5 %), A/A floor fixture-aa, "
        "single training seed, supervised bench, HW_LAB_SUPERVISED, deployment permission NONE."
    )


def test_not_proven_record_still_states_its_measured_rate(tmp_path: Path) -> None:
    record = _record(tmp_path, "below_rule")
    assert (record.gate_verdict, record.driving_finding) == (
        Gate2Verdict.NOT_PROVEN,
        "primary.success_rule",
    )
    assert "20/30 ID rollouts succeeded" in claim_sentence(record)


def test_invalid_evidence_record_carries_no_rate(tmp_path: Path) -> None:
    record = _record(tmp_path, "aa_setup_drift")
    assert record.gate_verdict is Gate2Verdict.INVALID_EVIDENCE
    assert (record.primary, record.exploratory, record.aa_floor) == (None, (), None)
    with pytest.raises(ValueError, match="no digest, no metric"):
        claim_sentence(record)


def test_invalid_record_with_a_rate_is_rejected(tmp_path: Path) -> None:
    data = _record(tmp_path).model_dump()
    data["gate_verdict"] = Gate2Verdict.INVALID_EVIDENCE
    with pytest.raises(ValidationError, match="carries no rate"):
        DecisionRecord.model_validate(data)


def test_deployment_permission_cannot_be_anything_but_none(tmp_path: Path) -> None:
    data = _record(tmp_path).model_dump()
    data["deployment_permission"] = "LAB"
    with pytest.raises(ValidationError, match="NONE"):
        DecisionRecord.model_validate(data)


def test_result_for_another_spec_is_refused(tmp_path: Path) -> None:
    bundle = build_post_session_bundle(tmp_path, THRESHOLDS)
    result = evaluate_post_session(bundle, THRESHOLDS)
    other = fixture_spec(THRESHOLDS, success_k_min=22)
    with pytest.raises(ValueError, match="different ExperimentSpec"):
        build_decision_record(other, result, "0" * 64)


def test_record_digest_is_stable(tmp_path: Path) -> None:
    assert _record(tmp_path / "a").record_digest() == _record(tmp_path / "b").record_digest()
