"""Transferred time profiles preserve twin identity and expose only current observations."""

import math

import numpy as np
import pytest

from kedalion.sim.relative_motion import RelativeMotionPlant


@pytest.fixture(scope="module")
def plant(so101_xml):
    return RelativeMotionPlant.from_xml(so101_xml)


def test_original_time_profile_preserves_every_trace_array(plant):
    ticks = 8
    profile = [math.sin(math.tau * i / 32) for i in range(ticks + 1)]
    native = plant.rollout([7, 11], "teacher", ticks=ticks)
    supplied = plant.rollout([7, 11], "teacher", ticks=ticks, donor_profile=profile)
    assert supplied.keys() == native.keys()
    for name in native:
        np.testing.assert_array_equal(supplied[name], native[name])


def test_same_past_and_action_can_have_different_next_error(plant):
    def policy(obs):
        assert set(obs) == {"paired", "receiver", "structured"}
        return np.sin(obs["paired"][:, :3]) / 32

    a = plant.rollout([3], policy, ticks=4, donor_profile=[0, 0.5, 1, 0.5, 0])
    b = plant.rollout([3], policy, ticks=4, donor_profile=[0, 0.5, 1, 1, 1])
    for key in ("paired", "proposed", "right_after"):
        np.testing.assert_array_equal(a[key][:, :3], b[key][:, :3])
    assert np.all(np.linalg.norm(a["next_error_m"][:, 2] - b["next_error_m"][:, 2], axis=1) > 0)
    assert np.any(a["paired"][:, 3] != b["paired"][:, 3])


def test_policy_cannot_change_future_by_mutating_the_supplied_program(plant):
    original = np.array([0, 0.5, -1.0, 0.25])
    editable = original.copy()

    def perturb(obs):
        editable.fill(0)
        return np.zeros_like(obs["paired"][:, :3])

    trace = plant.rollout([1], perturb, ticks=3, donor_profile=editable)
    control = plant.rollout([1], "hold", ticks=3, donor_profile=original)
    np.testing.assert_array_equal(trace["next_error_m"], control["next_error_m"])


@pytest.mark.parametrize("bad", [[1, 0], [0], [[0, 1]], [0, np.inf], [0, 1.01], [0, np.nan]])
def test_supplied_profile_refuses_invalid_shape_range_or_start_before_policy(plant, bad):
    def unexpected(_obs):
        pytest.fail("the policy ran before profile validation")

    with pytest.raises(ValueError, match="donor profile"):
        plant.rollout([1], unexpected, ticks=1, donor_profile=bad)
