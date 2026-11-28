"""Numerical controls for the two-coordinate synthetic imitation replay."""

import numpy as np
import pytest


def test_reads_its_own_quantized_history_and_keeps_a_continuous_plant():
    from kedalion.sim.imitation_feedback import rollout

    inputs = []

    def policy(observation):
        inputs.append(observation.copy())
        return observation + [1.0, -2.0]

    trace = rollout(policy, [40], [[0.25, 50.5]], ticks=3, response=0.5, grid=[0.5, 1.0])
    # Nearest-even puts 0.25 at 0 and 50.5 at 50. The latent state itself is not rounded.
    np.testing.assert_array_equal(np.array(inputs)[:, 0], [[0, 50], [0.5, 49], [1, 48]])
    np.testing.assert_array_equal(
        trace.post_state[:, 0], [[0.625, 49.25], [1.0625, 48.125], [1.53125, 47.0625]]
    )
    assert all(obs.dtype == np.float32 for obs in inputs)
    assert trace.post_state.dtype == np.float64


def test_planted_first_action_divergence_enters_every_reported_denominator():
    from kedalion.sim.imitation_feedback import paired_metrics, rollout

    def zero(obs):
        return np.zeros_like(obs)

    calls = 0

    def planted(obs):
        nonlocal calls
        result = zero(obs)
        if not calls:
            result[:, 0] = 1.0
        calls += 1
        return result

    args = dict(episode_ids=[35, 37], initial=[[0, 0], [2, 8]], ticks=3, response=0.5, grid=[1, 1])
    oracle = rollout(zero, **args)
    candidate = rollout(planted, **args)
    metrics = paired_metrics(candidate, oracle)
    assert metrics["episodes"] == 2 and metrics["post_states_per_coordinate"] == 6
    expected = (0.5 + 0.25 + 0.125) / 3
    assert metrics["arm_deg"] == pytest.approx(
        dict(
            mae=expected,
            rmse=np.sqrt((0.5**2 + 0.25**2 + 0.125**2) / 3),
            final_mae=0.125,
            max_abs=0.5,
        )
    )
    assert metrics["jaw_percentage_points"]["mae"] == 0
    assert metrics["per_episode_mae"] == [
        {"episode_id": i, "arm_deg": pytest.approx(expected), "jaw_percentage_points": 0.0}
        for i in [35, 37]
    ]


@pytest.mark.parametrize(
    "change",
    [
        {"episode_ids": [37, 35]},
        {"initial": [[0, 0], [2, 9]]},
        {"ticks": 2},
        {"response": 0.75},
        {"grid": [1, 0.5]},
    ],
)
def test_comparison_refuses_different_experimental_pairs(change):
    from kedalion.sim.imitation_feedback import paired_metrics, rollout

    args = dict(episode_ids=[35, 37], initial=[[0, 0], [2, 8]], ticks=3, response=0.5, grid=[1, 1])
    a = rollout(np.zeros_like, **args)
    b = rollout(np.zeros_like, **(args | change))
    with pytest.raises(ValueError, match="matched"):
        paired_metrics(a, b)


@pytest.mark.parametrize(
    "change",
    [
        {"episode_ids": [35, 35]},
        {"initial": [[0, 0], [2, np.nan]]},
        {"initial": [[0, 0]]},
        {"ticks": 0},
        {"response": 0},
        {"grid": [1, np.nan]},
    ],
)
def test_invalid_inputs_refused_before_policy_call(change):
    from kedalion.sim.imitation_feedback import rollout

    args = dict(episode_ids=[35, 37], initial=[[0, 0], [2, 8]], ticks=3, response=0.5, grid=[1, 1])
    with pytest.raises(ValueError):
        rollout(lambda obs: pytest.fail("called with invalid input"), **(args | change))


@pytest.mark.parametrize("bad", [lambda o: np.zeros(2), lambda o: np.full(o.shape, np.inf)])
def test_malformed_policy_output_is_refused(bad):
    from kedalion.sim.imitation_feedback import rollout

    with pytest.raises(ValueError, match="command"):
        rollout(bad, [32], [[0, 50]], ticks=1, response=1, grid=[1, 1])


def test_original_known_action_law_and_observation_boundary():
    from kedalion.sim.imitation_feedback import analytic_command, rollout

    result = analytic_command(np.array([[5, 40], [-10, 60]], dtype=np.float32))
    np.testing.assert_array_equal(result, np.float32([[5, 43], [-3, 58]]))
    assert result.dtype == np.float32
    trace = rollout(analytic_command, [32], [[5, 40]], ticks=2, response=1, grid=[1, 1])
    np.testing.assert_array_equal(trace.observations[:, 0], [[5, 40], [5, 43]])
    np.testing.assert_array_equal(trace.post_state[:, 0], np.float32([[5, 43], [5.6, 44.8]]))
