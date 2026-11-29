"""The model-only joint sampler records which original tick supplied each arm."""

import numpy as np
import pytest


@pytest.mark.parametrize("ages", [(0, 0), (1, 0), (0, 1), (1, 1)])
def test_age_uses_only_the_previous_or_current_realized_reading_per_arm(ages):
    from kedalion.sim.model_joint_sampling import JointSampler

    sampler = JointSampler(arm_age=ages, step_deg=None)
    q = np.arange(12, dtype=float).reshape(2, 6) / 7
    first = q.copy()
    obs, stamp = sampler.observe(q)
    assert stamp == (0, 0)
    np.testing.assert_array_equal(obs, first)
    # Mutating the caller's buffer cannot rewrite the recorded past or the returned sample.
    q += 0.13
    np.testing.assert_array_equal(obs, first)
    second, t = sampler.observe(q)
    assert t == (1 - ages[0], 1 - ages[1])
    for i, a in enumerate(ages):
        columns = slice(3 * i, 3 * i + 3)
        np.testing.assert_array_equal(second[:, columns], (first if a else q)[:, columns])
    third, t = sampler.observe(q + 0.1)
    assert t == (2 - ages[0], 2 - ages[1])
    with pytest.raises(ValueError, match="batch"):
        sampler.observe(q[:1])


def test_phase_and_rounding_are_independent_of_the_unquantized_plant():
    from kedalion.sim.model_joint_sampling import JointSampler

    q = np.deg2rad([[0.11, 1.26, -2.30, 1.74, -0.61, -1.11]])
    old = q.copy()
    base = JointSampler(arm_age=(0, 0), step_deg=1.0)
    phase = JointSampler(arm_age=(0, 0), step_deg=1.0, phase_fraction=0.5)
    np.testing.assert_allclose(np.rad2deg(base.observe(q)[0]), [[0, 1, -2, 2, -1, -1]])
    np.testing.assert_allclose(np.rad2deg(phase.observe(q)[0]), [[0.5, 1.5, -2.5, 1.5, -0.5, -1.5]])
    np.testing.assert_array_equal(q, old)


@pytest.mark.parametrize(
    "ages,step,offset",
    [
        ((0, 2), None, 0),
        ((True, 0), 1, 0),
        ((0,), 1, 0),
        ((0, 0), 0, 0),
        ((0, 0), np.nan, 0),
        ((0, 0), 1, 2),
        ((0, 0), None, 0.5),
    ],
)
def test_unsupported_observation_assumption_refuses(ages, step, offset):
    from kedalion.sim.model_joint_sampling import JointSampler

    with pytest.raises(ValueError):
        JointSampler(arm_age=ages, step_deg=step, phase_fraction=offset)


def test_refuses_bad_read_without_advancing_the_clock():
    from kedalion.sim.model_joint_sampling import JointSampler

    stream = JointSampler(arm_age=(1, 0), step_deg=None)
    for q in (np.ones((2, 5)), np.ones((2, 7)), np.full((2, 6), np.inf)):
        with pytest.raises(ValueError):
            stream.observe(q)
    _, t = stream.observe(np.ones((2, 6)))
    assert t == (0, 0)
