"""Statistical checks on synthetic replay errors; all values are fixture choices."""

import math

import pytest

from kedalion.sim.replay_residual_spec import BODY_KEYS, ReplayResidualSpec

KEY = "right_wrist_roll.pos"


def scorer(draft, **changes):
    from kedalion.sim.replay_residual_score import ResidualScores

    return ResidualScores(
        ReplayResidualSpec.model_validate(draft | {"min_segment_ticks": 2} | changes)
    )


def series(errors, start=0):
    rows = [
        {"tick": tick, "q_follower": dict.fromkeys(BODY_KEYS, 0.0)}
        for tick in range(start, start + len(errors))
    ]
    predicted = [dict.fromkeys(BODY_KEYS, 0.0) | {KEY: value} for value in errors]
    return rows, predicted


def test_pooled_rms_counts_predictions_not_initializations_or_segment_means(residual_draft):
    scores = scorer(residual_draft, min_scored_ticks=4)
    scores.add_segment("s-held", 1, *series([999.0, 4.0]))
    scores.add_segment("s-held", 1, *series([888.0, 0.0, 0.0, 0.0], start=9))
    result = scores.report()
    assert result["outcome"] == "PASS"  # (4²/4)**0.5 equals this fixture's 2° threshold.
    assert result["counts"] == {"held_out_sessions": 1, "segments": 2, "scored_ticks": 4}
    assert result["joints"][KEY] == {"rms_deg": 2.0, "threshold_deg": 2.0, "within": True}
    assert result["segments"][1] == {
        "session_id": "s-held",
        "episode_index": 1,
        "first_tick": 9,
        "last_tick": 12,
        "scored_ticks": 3,
    }
    assert set(result["joints"]) == set(BODY_KEYS)
    assert result["unmet_minima"] == []


def test_joint_above_its_own_threshold_fails_whole_study(residual_draft):
    scores = scorer(residual_draft, min_scored_ticks=1, min_held_out_segments=1)
    scores.add_segment("s-held", 0, *series([0, math.nextafter(2.0, 3.0)]))
    result = scores.report()
    assert result["outcome"] == "FAIL"
    assert result["joints"][KEY]["within"] is False
    assert all(result["joints"][other]["within"] for other in BODY_KEYS if other != KEY)


def test_missing_denominators_never_pass_or_fail_a_study(residual_draft):
    scores = scorer(
        residual_draft, held_out_sessions=["s-held", "s-other"], min_held_out_sessions=2
    )
    empty = scores.report()
    assert empty["outcome"] == "INSUFFICIENT_EVIDENCE"
    assert empty["joints"][KEY]["rms_deg"] is None
    scores.add_segment("s-held", 0, *series([0, 20]))
    report = scores.report()
    assert report["outcome"] == "INSUFFICIENT_EVIDENCE"
    assert set(report["unmet_minima"]) == {"held_out_sessions", "segments", "scored_ticks"}


@pytest.mark.parametrize("session", ["s-dev", "unregistered"])
def test_disallows_non_held_out_sessions(residual_draft, session):
    scores = scorer(residual_draft)
    with pytest.raises(ValueError, match="held.out"):
        scores.add_segment(session, 0, *series([0, 0]))


def test_overlapping_ranges_refuse_double_counting(residual_draft):
    scores = scorer(residual_draft)
    scores.add_segment("s-held", 0, *series([0, 1, 2], start=3))
    with pytest.raises(ValueError, match="overlap|order"):
        scores.add_segment("s-held", 0, *series([1, 1], start=5))
    assert scores.report()["counts"]["scored_ticks"] == 2


@pytest.mark.parametrize("problem", ["length", "joint", "nan", "bool", "overflow", "short", "gap"])
def test_invalid_segment_never_partially_updates_totals(residual_draft, problem):
    scores = scorer(residual_draft)
    rows, predictions = series([0, 1, 0])
    if problem == "length":
        predictions.pop()
    if problem == "joint":
        del predictions[-1][KEY]
    if problem == "nan":
        rows[-1]["q_follower"][KEY] = math.nan
    if problem == "bool":
        predictions[-1][KEY] = False
    if problem == "overflow":
        rows[-1]["q_follower"][KEY], predictions[-1][KEY] = 1e308, -1e308
    if problem == "short":
        rows, predictions = rows[:1], predictions[:1]
    if problem == "gap":
        rows[-1]["tick"] += 1
    with pytest.raises(ValueError):
        scores.add_segment("s-held", 0, rows, predictions)
    assert scores.report()["counts"]["scored_ticks"] == 0


def test_large_finite_errors_have_representable_rms(residual_draft):
    scores = scorer(residual_draft)
    scores.add_segment("s-held", 0, *series([0, 1e300, 1e300]))
    assert scores.report()["joints"][KEY]["rms_deg"] == pytest.approx(1e300)
