"""Exercise the paired generated teacher, observations and independent FK outcomes."""

import numpy as np
import pytest


@pytest.fixture(scope="module")
def plant(so101_xml):
    from kedalion.sim.relative_motion import RelativeMotionPlant

    return RelativeMotionPlant.from_xml(so101_xml)


def test_twin_initial_conditions_and_causal_teacher_have_named_units(plant):
    trace = plant.rollout([7, 12], "teacher", response=1.0, ticks=6)
    np.testing.assert_array_equal(trace["group"], [7, 7, 12, 12])
    np.testing.assert_array_equal(trace["direction"], [-1, 1, -1, 1])
    assert (
        trace["paired"].shape == trace["structured"].shape == trace["receiver"].shape == (4, 6, 12)
    )
    np.testing.assert_array_equal(trace["paired"][::2, 0], trace["paired"][1::2, 0])
    np.testing.assert_allclose(trace["labels"][:, 0], 0, atol=1e-14)
    np.testing.assert_allclose(trace["current_error_m"][:, 0], 0, atol=1e-14)
    np.testing.assert_allclose(trace["structured"][:, :, 3:6], trace["current_error_m"])
    np.testing.assert_array_equal(trace["structured"][:, :, 6:], 0)
    np.testing.assert_array_equal(trace["receiver"][:, :, 6:], 0)
    np.testing.assert_array_equal(trace["receiver"][:, :, :3], trace["paired"][:, :, 3:6])
    assert np.linalg.norm(trace["next_error_m"][:, 0]) > 0
    np.testing.assert_allclose(trace["next_error_m"][:, :-1], trace["current_error_m"][:, 1:])
    np.testing.assert_allclose(trace["proposed"], trace["labels"])


def test_a_constant_policy_reads_its_own_feedback_and_has_no_future_donor(plant):
    observations = []
    increment = np.array([0.006, -0.003, 0.005])

    def command(batch):
        assert set(batch) == {"paired", "structured", "receiver"}
        observations.append(batch["paired"].copy())
        batch["paired"][:] = 1234  # A policy cannot alter the recorded source or the plant.
        return np.tile(increment, (len(batch["receiver"]), 1))

    trace = plant.rollout([1], command, response=0.5, ticks=4)
    assert not trace["clipped"].any()
    np.testing.assert_allclose(
        trace["right_after"] - trace["paired"][:, :, 3:6],
        np.broadcast_to(0.5 * increment, (2, 4, 3)),
        atol=1e-15,
    )
    np.testing.assert_array_equal(np.stack(observations, axis=1), trace["paired"])
    np.testing.assert_array_equal(trace["right_after"][:, :-1], trace["paired"][:, 1:, 3:6])


def test_model_joint_ranges_clip_large_synthetic_targets(plant):
    trace = plant.rollout([5], lambda obs: np.full((2, 3), 100.0), response=1.0, ticks=2)
    assert trace["clipped"].all()
    expected = np.broadcast_to(plant.receiver_ranges[:, 1], (2, 2, 3))
    np.testing.assert_allclose(trace["right_after"], expected, rtol=0, atol=1e-14)


def test_jacobian_teacher_matches_finite_difference_in_world_meters(plant):
    from kedalion.sim.relative_motion import teacher_increment

    receiver = plant.receiver_ranges.mean(axis=1)
    donor = receiver.copy()
    xyz, right, jac = plant.geometry(donor, receiver)
    assert xyz.shape == right.shape == (3,)
    eps = 1e-6
    delta = np.eye(3) * eps
    approx = np.column_stack(
        [
            (plant.geometry(donor, receiver + dq)[1] - plant.geometry(donor, receiver - dq)[1])
            / (2 * eps)
            for dq in delta
        ]
    )
    np.testing.assert_allclose(jac, approx, atol=2e-10, rtol=0)
    error = np.array([0.002, -0.001, 0.0005])
    inc = teacher_increment(jac, error)
    assert np.linalg.norm(error - jac @ inc) < np.linalg.norm(error)
    np.testing.assert_array_equal(teacher_increment(np.zeros((3, 3)), error), np.zeros(3))


def test_scoring_uses_next_tick_vector_and_complete_twins(plant):
    from kedalion.sim.relative_motion import score

    trace = plant.rollout([1, 7], "hold", response=1.0, ticks=8)
    metrics = score(trace)
    norms = 1000 * np.linalg.norm(trace["next_error_m"], axis=2)
    assert metrics["groups"] == 2 and metrics["episodes"] == 4 and metrics["steps"] == 32
    assert metrics["next_mean_mm"] == pytest.approx(norms.mean())
    assert metrics["next_rms_mm"] == pytest.approx(np.sqrt((norms**2).mean()))
    assert metrics["final_mean_mm"] == pytest.approx(norms[:, -1].mean())
    assert metrics["clipped_steps"] == 0
    np.testing.assert_allclose(
        metrics["axis_mae_mm"], 1000 * np.mean(abs(trace["next_error_m"]), axis=(0, 1))
    )
    with pytest.raises(ValueError, match="twin"):
        score(trace | {"direction": np.ones(4)})


def test_offline_plant_refuses_unusable_policy_output_or_group_plan(plant):
    with pytest.raises(ValueError, match="group"):
        plant.rollout([1, 1], "hold", response=1.0, ticks=1)
    with pytest.raises(ValueError, match="response"):
        plant.rollout([1], "hold", response=0, ticks=1)
    for response in (np.zeros((2, 2)), np.full((2, 3), np.nan)):
        with pytest.raises(ValueError, match="finite"):
            plant.rollout([1], lambda _obs, v=response: v, response=1.0, ticks=1)


def test_teacher_keeps_unclipped_proposal_and_labels_the_applied_increment(plant, monkeypatch):
    from kedalion.sim import relative_motion

    monkeypatch.setattr(relative_motion, "teacher_increment", lambda _j, _e: np.full(3, 100.0))
    trace = plant.rollout([5], "teacher", response=1.0, ticks=2)
    np.testing.assert_array_equal(trace["proposed"], 100.0)
    np.testing.assert_allclose(trace["labels"], trace["applied"], atol=1e-14)
    assert trace["clipped"].all()
