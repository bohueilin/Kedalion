from pathlib import Path

import pytest
from pydantic import ValidationError

from kedalion.evidence.bundle import seal_bundle, write_manifest, write_sha256sums
from kedalion.gates.gate2_common import InvalidEvidence
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    build_post_session_bundle,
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
    evaluate_post_session,
)
from kedalion.gates.verdicts import Gate2Verdict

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


def test_clean_control_is_proven_with_table_7b_numbers(
    tmp_path: Path, thresholds: Gate2Thresholds
) -> None:
    result = evaluate_post_session(build_post_session_bundle(tmp_path, thresholds), thresholds)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.PROVEN,
        "all_criteria_passed",
    )
    primary = result.measurements["conditions"]["ID"]
    assert (primary["k"], primary["n"]) == (27, 30)
    # Table 7b: 27/30 -> [0.744, 0.965].
    assert (round(primary["wilson_low"], 3), round(primary["wilson_high"], 3)) == (
        0.744,
        0.965,
    )
    ood = result.measurements["conditions"]["OOD-L"]
    assert (ood["k"], ood["n"]) == (6, 10)
    floor = result.measurements["aa_floor"]
    assert (floor["k_aa1"], floor["k_aa2"], floor["status"]) == (16, 15, "WITHIN_BAND")
    assert result.measurements["timeout_s"] == 160.0


def test_sealed_bundle_regates_byte_identically(
    tmp_path: Path, thresholds: Gate2Thresholds
) -> None:
    bundle = write_post_session(tmp_path, post_session_content(thresholds))
    sealed = seal_bundle(bundle, lambda d: evaluate_post_session(d, thresholds).to_json_dict())
    assert sealed["verdict"] == "PROVEN"
    assert evaluate_post_session(bundle, thresholds).to_json_dict() == sealed


def _verdict_with(
    tmp_path: Path, thresholds: Gate2Thresholds, hard: int
) -> tuple[Gate2Verdict, str]:
    content = post_session_content(thresholds)
    assert content.rollouts is not None
    for row in content.rollouts[:hard]:
        row["hard_intervention"] = True
    bundle = write_post_session(tmp_path / f"hard-{hard}", content)
    write_manifest(bundle)
    write_sha256sums(bundle)
    result = evaluate_post_session(bundle, thresholds)
    return result.verdict, result.driving_finding


def test_hard_intervention_guardrail_scales_with_n(
    tmp_path: Path, thresholds: Gate2Thresholds
) -> None:
    # Table 7c: "> 2 per 20 rollouts". At n = 30 the limit is 3; 3 interventions on successful
    # episodes leave 24/30 counted successes, still >= 21.
    assert _verdict_with(tmp_path, thresholds, 3) == (
        Gate2Verdict.PROVEN,
        "all_criteria_passed",
    )
    assert _verdict_with(tmp_path, thresholds, 4) == (
        Gate2Verdict.NOT_PROVEN,
        "guardrail.hard_interventions",
    )
