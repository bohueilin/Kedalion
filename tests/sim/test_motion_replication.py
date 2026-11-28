"""Local source and population checks for a prospectively frozen replication."""

import numpy as np
import pytest


def test_schedule_keeps_training_review_and_fresh_groups_disjoint():
    from kedalion.sim.motion_replication import fresh_groups

    groups = [int(g) for chunk in range(8) for g in fresh_groups(chunk)]
    assert groups == list(range(128, 384))
    assert not set(groups) & set(range(128))
    for invalid in [-1, 8, True]:
        with pytest.raises(ValueError):
            fresh_groups(invalid)


@pytest.mark.parametrize(
    "issue", ["training", "prior_evaluation", "swapped_chunk", "repeated", "direction"]
)
def test_valid_group_identifiers_cannot_leak_or_reorder_a_chunk(issue):
    from kedalion.sim.motion_replication import check_chunk, fresh_groups

    groups = np.repeat(fresh_groups(0), 2)
    signs = np.tile([-1, 1], 32)
    check_chunk(0, groups, signs)
    if issue == "training":
        groups[:2] = 3
    if issue == "prior_evaluation":
        groups[:2] = 96
    if issue == "swapped_chunk":
        groups = np.repeat(fresh_groups(1), 2)
    if issue == "repeated":
        groups[-2:] = groups[:2]
    if issue == "direction":
        signs[:2] = signs[1::-1]
    with pytest.raises(ValueError, match="twin"):
        check_chunk(0, groups, signs)


def test_wrong_source_and_action_mapping_refuse():
    from kedalion.sim.motion_replication import TRAINING_SOURCE_SHA, action_map, check_inputs

    m = action_map()
    check_inputs(TRAINING_SOURCE_SHA, m)
    for bad in [
        m | {"horizon": 1},
        m | {"axes": list(reversed(m["axes"]))},
        m | {"units": "degrees"},
        m | {"control": "target"},
    ]:
        with pytest.raises(ValueError, match="action"):
            check_inputs(TRAINING_SOURCE_SHA, bad)
    with pytest.raises(ValueError, match="source"):
        check_inputs("0" * 64, m)


def test_whole_group_contrast_preserves_signed_pairing_and_both_cohort_sizes():
    from kedalion.sim.motion_replication import paired_contrast

    for population, groups in [("original", range(96, 128)), ("fresh", range(128, 384))]:

        def series(delta, groups=groups):
            return [{"group": g, "mm": float(g + delta)} for g in groups]

        r = paired_contrast(series(-2), series(0), population)
        assert r["groups"] == list(groups)
        assert r["group_delta_mm"] == [-2.0] * len(groups)
        assert r["mean_delta_mm"] == -2 and r["interval_95_mm"] == [-2, -2]
        assert r["lower_equal_higher"] == [len(groups), 0, 0]
        with pytest.raises(ValueError, match="order"):
            paired_contrast(series(0), series(0)[::-1], population)
        with pytest.raises(ValueError, match="order"):
            paired_contrast(series(0)[2:], series(0)[2:], population)
        bad = series(0)
        bad[2]["mm"] = float("nan")
        with pytest.raises(ValueError, match="finite"):
            paired_contrast(bad, series(0), population)
