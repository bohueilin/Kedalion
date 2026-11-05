from pathlib import Path

import pytest
from pydantic import ValidationError

from kedalion.gates.gate2_common import InvalidEvidence
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    post_session_content,
    write_post_session,
)
from kedalion.gates.post_session import (
    POST_SESSION_FILES,
    AARecord,
    RolloutRecord,
    SessionHeader,
    _aa_floor,
    _check_bindings,
    _check_rollouts,
    _condition_stats,
    _guardrails,
)

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"


@pytest.fixture(scope="module")
def thresholds() -> Gate2Thresholds:
    return Gate2Thresholds.from_yaml(CONFIG)


def test_fixture_bundle_holds_the_post_session_files(
    tmp_path: Path, thresholds: Gate2Thresholds
) -> None:
    bundle = write_post_session(tmp_path, post_session_content(thresholds))
    names = sorted(path.name for path in bundle.iterdir())
    assert names == ["aa_block.jsonl", "eval_spec.json", "rollouts.jsonl", "session.json"]
    assert len((bundle / "rollouts.jsonl").read_text().splitlines()) == 30 + 10
    assert len((bundle / "aa_block.jsonl").read_text().splitlines()) == 2 * 20


def test_fixture_rows_parse_as_post_session_records(thresholds: Gate2Thresholds) -> None:
    content = post_session_content(thresholds)
    assert content.rollouts is not None and content.aa_rows is not None
    assert sorted(POST_SESSION_FILES) == [
        "aa_block.jsonl",
        "eval_spec.json",
        "rollouts.jsonl",
        "session.json",
    ]
    SessionHeader.model_validate(content.session)
    rollouts = [RolloutRecord.model_validate(row) for row in content.rollouts]
    assert [r.condition for r in rollouts].count("ID") == 30
    assert {AARecord.model_validate(row).alias for row in content.aa_rows} == {"AA_1", "AA_2"}
    with pytest.raises(ValidationError):
        RolloutRecord.model_validate({**content.rollouts[0], "operator": "P1"})


def test_bindings_and_schedule_checks_reject_drift(
    tmp_path: Path, thresholds: Gate2Thresholds
) -> None:
    content = post_session_content(thresholds)
    assert content.rollouts is not None and content.aa_rows is not None
    bundle = write_post_session(tmp_path, content)
    session = SessionHeader.model_validate(content.session)
    rollouts = [RolloutRecord.model_validate(row) for row in content.rollouts]
    aa_rows = [AARecord.model_validate(row) for row in content.aa_rows]
    _check_bindings(bundle, thresholds, session, content.spec)
    _check_rollouts(content.spec, rollouts, aa_rows)
    other = session.model_copy(update={"spec_digest": "0" * 64})
    with pytest.raises(InvalidEvidence) as bound:
        _check_bindings(bundle, thresholds, other, content.spec)
    assert bound.value.finding.id == "spec.digest"
    with pytest.raises(InvalidEvidence) as short:
        _check_rollouts(content.spec, rollouts[:-1], aa_rows)
    assert short.value.finding.id == "rollouts.schedule"


def test_counts_follow_table_7d_and_guardrails_name_episodes(
    thresholds: Gate2Thresholds,
) -> None:
    content = post_session_content(thresholds)
    assert content.rollouts is not None and content.aa_rows is not None
    limits = thresholds.post_session
    # Table 7d: a timed-out success counts as a failure.
    content.rollouts[0]["duration_s"] = content.spec.timeout_s + 1.0
    content.rollouts[1]["max_motor_temp_c"] = limits.motor_temp_max_c
    rollouts = [RolloutRecord.model_validate(row) for row in content.rollouts]
    stats = _condition_stats(content.spec, rollouts, "ID")
    assert (stats["k"], stats["n"], stats["timed_out"]) == (26, 30, 1)
    findings = _guardrails(content.spec, rollouts, {"ID": stats}, limits)
    assert [f.id for f in findings] == ["guardrail.motor_temperature"]
    aa_rows = [AARecord.model_validate(row) for row in content.aa_rows]
    assert _aa_floor(content.spec, aa_rows, limits).status == "WITHIN_BAND"
    with pytest.raises(InvalidEvidence) as shape:
        _aa_floor(content.spec, aa_rows[:-1], limits)
    assert shape.value.finding.id == "aa.block_shape"
