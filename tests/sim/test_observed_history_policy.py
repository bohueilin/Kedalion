"""Train and replay a generated policy using only observations available at that tick."""

import numpy as np
import pytest


def test_controller_keeps_its_actual_previous_and_opening_and_ignores_source_hints():
    from kedalion.sim.observed_history_policy import ObservedHistoryPolicy

    coef = np.zeros((19, 6))
    coef[7 + 0, 3] = 2
    coef[13 + 3, 3] = 3
    ctl = ObservedHistoryPolicy(coef, history=True, initial=True)
    raw = np.zeros((2, 12))
    raw[1, 0] = 0.25
    raw[:, 6:] = 1e15
    base = raw.copy()
    proposal = ctl({"paired": raw})
    np.testing.assert_array_equal(proposal, 0)
    # Change the same backing array to prove the first observation was retained by value.
    raw[:, 0] += np.deg2rad([5, 7])
    raw[:, 3] = np.deg2rad([4, 2])
    raw[:, 6:] = -9e20
    second = ctl({"paired": raw})
    np.testing.assert_allclose(np.rad2deg(second[:, 0]), [2 * 5 - 3 * 4, 2 * 7 - 3 * 2], atol=3e-6)
    np.testing.assert_allclose(second[:, 1:], 0)
    raw[:, 0] += np.deg2rad(1)
    third = ctl({"paired": raw})
    np.testing.assert_allclose(np.rad2deg(third[:, 0]), [2 - 3 * 4, 2 - 3 * 2], atol=3e-6)
    assert np.array_equal(ctl.issue_features[0][:, 7:], np.zeros((2, 12)))
    assert not np.shares_memory(ctl.issue_features[0], raw)
    fresh = ObservedHistoryPolicy(coef, history=True, initial=True)
    np.testing.assert_array_equal(fresh({"paired": base}), 0)


def test_training_rows_use_each_episode_start_and_never_cross_an_episode_boundary():
    from kedalion.sim.observed_history_policy import fit_observed_feedback

    rng = np.random.default_rng(127)
    q = rng.normal(size=(8, 10, 6)).astype(np.float32)
    fit = fit_observed_feedback(q, history=True, initial=True)
    a, b = q[:, :-1].astype(float), q[:, 1:].astype(float)
    prev = np.concatenate([a[:, :1], a[:, :-1]], axis=1)
    rows = np.concatenate([np.ones((*a.shape[:2], 1)), a, a - prev, q[:, :1] - a], axis=2).reshape(
        -1, 19
    )
    expected = np.linalg.lstsq(rows, (b - a).reshape(-1, 6), rcond=None)[0]
    np.testing.assert_allclose(expected, fit["coefficients"])
    assert fit["rows"] == 8 * 9 and fit["rank"] == np.linalg.matrix_rank(rows)


def test_constant_velocity_uses_realized_receiver_motion_and_refuses_batch_changes():
    from kedalion.sim.observed_history_policy import ObservedHistoryPolicy

    ctl = ObservedHistoryPolicy(None, history=True, initial=False)
    pose = np.zeros((2, 12))
    pose[:, 3] = 1
    np.testing.assert_array_equal(ctl({"paired": pose}), 0)
    pose[:, 3] += 0.1
    np.testing.assert_allclose(ctl({"paired": pose})[:, 0], 0.1, atol=1e-7)
    with pytest.raises(ValueError, match="batch"):
        ctl({"paired": pose[:1]})


@pytest.mark.parametrize("case", ["wrong_shape", "nonfinite", "feature_count", "bad_positions"])
def test_missing_or_invalid_observation_contract_refuses(case):
    from kedalion.sim.observed_history_policy import ObservedHistoryPolicy, fit_observed_feedback

    if case == "feature_count":
        with pytest.raises(ValueError):
            ObservedHistoryPolicy(np.ones((13, 6)), history=True, initial=True)
        return
    if case == "bad_positions":
        with pytest.raises(ValueError):
            fit_observed_feedback(np.ones((2, 1, 6), np.float32), history=True, initial=False)
        return
    ctl = ObservedHistoryPolicy(np.zeros((7, 6)), history=False, initial=False)
    data = np.zeros((2, 5 if case == "wrong_shape" else 12))
    if case == "nonfinite":
        data[0, 1] = np.nan
    with pytest.raises(ValueError):
        ctl({"paired": data})


def test_observed_finite_inputs_with_overflowing_output_refuse():
    from kedalion.sim.observed_history_policy import ObservedHistoryPolicy

    weights = np.full((7, 6), np.finfo(float).max)
    policy = ObservedHistoryPolicy(weights, history=False, initial=False)
    with pytest.raises(ValueError, match="increment"):
        policy({"paired": np.ones((1, 6))})
