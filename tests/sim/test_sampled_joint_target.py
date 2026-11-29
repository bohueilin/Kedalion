"""Separate the sensed pose used by a controller from the simulator pose that realizes a target."""

import numpy as np
import pytest

from kedalion.sim.model_joint_sampling import JointSampler
from kedalion.sim.sampled_joint_target import SampledJointTarget


def pose(donor, receiver):
    return {"paired": np.deg2rad([[donor] * 3 + [receiver] * 3])}


@pytest.mark.parametrize(("anchor", "goal_deg"), [("sensed", 3.0), ("live_increment", 13.0)])
def test_identical_stale_policy_input_does_not_supply_current_state_to_absolute_target(
    anchor, goal_deg
):
    seen = []

    def learner(obs):
        seen.append(obs["paired"].copy())
        return np.full((1, 3), np.deg2rad(2.0))

    policy = SampledJointTarget(learner, JointSampler(arm_age=(0, 1), step_deg=None), anchor)
    policy(pose(0.0, 1.0))
    move = policy(pose(10.0, 11.0))
    np.testing.assert_allclose(np.rad2deg(seen[-1]), [[10] * 3 + [1] * 3])
    assert policy.history[-1]["source_ticks"] == (1, 0)
    np.testing.assert_allclose(np.rad2deg(move) + 11, goal_deg)
    np.testing.assert_allclose(np.rad2deg(policy.history[-1]["target"]), goal_deg)


def test_quantized_zero_increment_holds_the_actual_sampled_grid_target():
    sensor = JointSampler(arm_age=(0, 0), step_deg=1)
    p = SampledJointTarget(lambda _: np.zeros((1, 3)), sensor, "sensed")
    move = p(pose(0.0, 0.4))
    np.testing.assert_allclose(np.rad2deg(move), [[-0.4] * 3])
    np.testing.assert_allclose(p.history[0]["target"], 0.0)


def test_measured_controller_must_supply_one_finite_increment_for_each_joint():
    p = SampledJointTarget(
        lambda _: np.zeros((1, 1)), JointSampler(arm_age=(0, 0), step_deg=None), "sensed"
    )
    with pytest.raises(ValueError, match="increment"):
        p(pose(0.0, 3.0))
    with pytest.raises(ValueError, match="anchor"):
        SampledJointTarget(None, None, "fresh_teacher")
