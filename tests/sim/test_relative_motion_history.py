import numpy as np
import pytest


def test_history_resets_and_contains_only_current_minus_previous_per_arm():
    from kedalion.sim.relative_motion_history import site_step

    a = np.arange(24, dtype=float).reshape(4, 2, 3)
    b = a.copy()
    b[:, 0] += np.array([1, -2, 3])
    b[:, 1] += np.array([-0.5, 0.25, 0.75])
    np.testing.assert_array_equal(site_step(a, None), np.zeros((4, 6)))
    expected = np.tile([1, -2, 3, -0.5, 0.25, 0.75], (4, 1))
    np.testing.assert_array_equal(site_step(b, a), expected)
    np.testing.assert_array_equal(site_step(b, None), np.zeros((4, 6)))
    with pytest.raises(ValueError):
        site_step(b, a[:2])


def test_group_permutation_keeps_direction_partition_and_whole_trajectory_order():
    from kedalion.sim.relative_motion_history import shuffled_sources

    group = np.repeat([96, 97, 98, 99], 2)
    sign = np.tile([-1, 1], 4)
    ids = shuffled_sources(group, sign, 41042)
    assert sorted(ids) == list(range(8))
    assert np.all(group[ids] != group)
    np.testing.assert_array_equal(sign[ids], sign)
    np.testing.assert_array_equal(group[ids[::2]], group[ids[1::2]])
    # Same group map, despite a different original episode ordering.
    order = [4, 1, 7, 2, 5, 3, 0, 6]
    reordered = shuffled_sources(group[order], sign[order], 41042)
    np.testing.assert_array_equal(group[order][reordered], group[ids][order])


@pytest.mark.parametrize(
    "g,d", [([0, 0], [-1, 1]), ([0, 0, 1, 1], [-1, 1, 1, 1]), ([0, 0, 1], [1, -1, 1])]
)
def test_shuffle_refuses_degenerate_or_incomplete_twins(g, d):
    from kedalion.sim.relative_motion_history import shuffled_sources

    with pytest.raises(ValueError):
        shuffled_sources(g, d, 42)


def test_base_genuine_and_shuffled_differ_only_in_past_motion_fields():
    from kedalion.sim.relative_motion_history import history_features

    b = np.ones((4, 12))
    b[:, 6:] = 0
    delta = np.arange(24).reshape(4, 6)
    perm = np.array([2, 3, 0, 1])
    for mode, expect in [("zero", np.zeros((4, 6))), ("genuine", delta), ("shuffled", delta[perm])]:
        value = history_features(b, delta, mode, perm)
        np.testing.assert_array_equal(value[:, :6], b[:, :6])
        np.testing.assert_array_equal(value[:, 6:], expect)
    np.testing.assert_array_equal(b[:, 6:], 0)
    with pytest.raises(ValueError):
        history_features(b, delta, "shuffled", [0, 0, 1, 2])
    b[:, 6] = 1
    with pytest.raises(ValueError):
        history_features(b, delta, "genuine", perm)
