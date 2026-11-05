import json
import re

import pytest
from pydantic import ValidationError

from kedalion.experiments.spec import REQUIRED_LABELS, ExperimentSpec

HEX_A = "a" * 64
HEX_B = "b" * 64


def _draft(**overrides: object) -> dict:
    draft = {
        "experiment_id": "stage-a-task1-act",
        "decision_owner": "owner",
        "question": "Does the ACT checkpoint reach the Stage C entry rule on Task 1 ID?",
        "task": "task1-portafilter-replica",
        "variation_axis": "condition:ID",
        "conditions": [{"name": "ID", "schedule": [f"ic-{i:02d}" for i in range(30)]}],
        "success_k_min": 21,
        "checkpoint_digest": HEX_A,
        "checkpoint_rule": "checkpoints/last at the preregistered step",
        "calibration_hash": HEX_B,
        "median_demo_s": 40.0,
        "timeout_factor": 4.0,
        "seeds": {"ic_order_seed": 1, "alias_seed": 2, "training_seeds": [1000]},
        "ic_template_digest": HEX_A,
        "rubric_sha256": HEX_B,
        "power_statement": "n = 30 resolves only large effects (Table 7b).",
        "aa_floor_id": "aa-2026-12-01",
        "blinding_statement": "unblinded pilot",
        "gate_thresholds_digest": HEX_A,
        "frozen_at_utc": "2026-12-01T09:00:00Z",
    }
    draft.update(overrides)
    return draft


def _load(draft: dict) -> ExperimentSpec:
    return ExperimentSpec.model_validate_json(json.dumps(draft))


def test_valid_draft_loads_with_defaults() -> None:
    spec = _load(_draft())
    assert spec.scope == "HW_LAB_SUPERVISED"
    assert spec.primary_condition == "ID"
    assert spec.labels == REQUIRED_LABELS
    assert spec.timeout_s == 160.0
    assert spec.n_training_seeds == 1
    assert len(spec.condition("ID").schedule) == 30


def test_digest_is_canonical_and_order_independent() -> None:
    draft = _draft()
    reordered = dict(reversed(list(draft.items())))
    assert _load(draft).digest() == _load(reordered).digest()
    assert re.fullmatch(r"[0-9a-f]{64}", _load(draft).digest())
    assert _load(_draft(success_k_min=22)).digest() != _load(draft).digest()


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"timeout_factor": 2.5}, "greater than or equal to 3"),
        ({"timeout_factor": 5.5}, "less than or equal to 5"),
        ({"success_k_min": 31}, "exceeds n = 30"),
        ({"primary_condition": "OOD-L"}, "has no schedule"),
        ({"labels": ["HW_LAB_SUPERVISED"]}, "REQUIRED_LABELS verbatim"),
        ({"experiment_id": "Stage_A"}, "String should match pattern"),
        ({"checkpoint_digest": "A" * 64}, "String should match pattern"),
        ({"frozen_at_utc": "2026-12-01 09:00"}, "String should match pattern"),
        ({"variation_axis": "policy:ACT,condition:ID"}, "String should match pattern"),
        ({"unexpected": 1}, "Extra inputs are not permitted"),
    ],
)
def test_invalid_drafts_are_rejected(overrides: dict, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        _load(_draft(**overrides))


def test_duplicate_condition_is_rejected() -> None:
    plan = {"name": "ID", "schedule": ["ic-00"]}
    with pytest.raises(ValidationError, match="each condition appears once"):
        _load(_draft(conditions=[plan, plan], success_k_min=1))


def test_spec_is_immutable() -> None:
    spec = _load(_draft())
    with pytest.raises(ValidationError):
        spec.success_k_min = 1  # type: ignore[misc]
