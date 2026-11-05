import json
from pathlib import Path

import pytest

from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex
from kedalion.experiments.spec import (
    ExperimentSpec,
    FrozenSpecMismatch,
    check_frozen,
    freeze,
    load_spec,
    spec_file_bytes,
)

HEX = "c" * 64


def _spec(**overrides: object) -> ExperimentSpec:
    draft = {
        "experiment_id": "stage-a-task1-act",
        "decision_owner": "owner",
        "question": "Q?",
        "task": "task1-portafilter-replica",
        "variation_axis": "condition:ID",
        "conditions": [{"name": "ID", "schedule": ["ic-00", "ic-01", "ic-02"]}],
        "success_k_min": 2,
        "checkpoint_digest": HEX,
        "checkpoint_rule": "last",
        "calibration_hash": HEX,
        "median_demo_s": 40.0,
        "timeout_factor": 3.0,
        "seeds": {"ic_order_seed": 1, "alias_seed": 2, "training_seeds": [1000]},
        "ic_template_digest": HEX,
        "rubric_sha256": HEX,
        "power_statement": "p",
        "aa_floor_id": "aa-1",
        "blinding_statement": "b",
        "gate_thresholds_digest": HEX,
        "frozen_at_utc": "2026-12-01T09:00:00Z",
    }
    draft.update(overrides)
    return ExperimentSpec.model_validate_json(json.dumps(draft))


def test_freeze_writes_canonical_bytes_plus_lf(tmp_path: Path) -> None:
    spec = _spec()
    target = tmp_path / "experiments" / "stage-a-task1-act.json"
    digest = freeze(spec, target)
    stored = target.read_bytes()
    assert stored == canonical_json_bytes(spec.model_dump(mode="json")) + b"\n"
    assert digest == sha256_hex(stored[:-1]) == spec.digest()


def test_refreeze_of_identical_spec_is_a_no_op(tmp_path: Path) -> None:
    target = tmp_path / "s.json"
    assert freeze(_spec(), target) == freeze(_spec(), target)


def test_freeze_refuses_to_overwrite_a_different_spec(tmp_path: Path) -> None:
    target = tmp_path / "s.json"
    freeze(_spec(), target)
    with pytest.raises(FrozenSpecMismatch, match="append-only"):
        freeze(_spec(success_k_min=3), target)
    assert target.read_bytes() == spec_file_bytes(_spec())


def test_check_frozen_accepts_the_same_spec(tmp_path: Path) -> None:
    target = tmp_path / "s.json"
    freeze(_spec(), target)
    assert check_frozen(_spec(), target) == _spec().digest()


def test_check_frozen_rejects_an_edited_spec(tmp_path: Path) -> None:
    target = tmp_path / "s.json"
    freeze(_spec(), target)
    with pytest.raises(FrozenSpecMismatch, match="differs from frozen file s.json"):
        check_frozen(_spec(success_k_min=3), target)


def test_check_frozen_rejects_non_canonical_bytes_of_the_same_content(
    tmp_path: Path,
) -> None:
    target = tmp_path / "s.json"
    target.write_text(json.dumps(_spec().model_dump(mode="json"), indent=2), encoding="utf-8")
    with pytest.raises(FrozenSpecMismatch):
        check_frozen(_spec(), target)


def test_check_frozen_rejects_a_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FrozenSpecMismatch, match="not frozen: absent.json"):
        check_frozen(_spec(), tmp_path / "absent.json")


def test_load_spec_round_trips_a_pretty_printed_draft(tmp_path: Path) -> None:
    draft = tmp_path / "draft.json"
    draft.write_text(json.dumps(_spec().model_dump(mode="json"), indent=2), encoding="utf-8")
    assert load_spec(draft) == _spec()
