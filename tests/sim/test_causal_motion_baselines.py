"""A generated episode supplies strictly causal baseline features and within-episode labels."""

import numpy as np
import pytest


def trajectories(groups=4, ticks=8):
    rng = np.random.default_rng(818)
    starts = rng.normal(size=(groups, 6)).repeat(2, axis=0)
    motion = rng.normal(size=(groups, 6)).repeat(2, axis=0)
    motion *= np.tile([-1, 1], groups)[:, None]
    return (starts[:, None, :] + motion[:, None, :] * np.arange(ticks)[None, :, None]).astype(
        np.float32
    )


def test_first_tick_has_zero_history_and_last_target_stays_in_its_episode():
    from kedalion.sim.causal_motion_baselines import forecast_rows

    q = trajectories()
    x, y, anchor = forecast_rows(q[[2, 3]], 2, include_history=True)
    assert x.shape == (2, 5, 13) and np.all(x[:, :, 0] == 1)
    np.testing.assert_array_equal(x[:, 0, 7:], 0)
    np.testing.assert_array_equal(x[:, 1, 7:], q[[2, 3], 1].astype(float) - q[[2, 3], 0])
    np.testing.assert_array_equal(anchor, q[[2, 3], :5])
    np.testing.assert_array_equal(y[:, -1], q[[2, 3], -1])
    altered = q[[2, 3]].copy()
    altered[:, 3:] += 900
    new_x, new_y, _ = forecast_rows(altered, 2, include_history=True)
    np.testing.assert_array_equal(new_x[:, :3], x[:, :3])
    assert not np.array_equal(new_y, y)
    np.testing.assert_array_equal(forecast_rows(q, 0, include_history=False)[0].shape, (8, 7, 7))


def test_out_of_space_difference_matches_lost_anchor_projection():
    from kedalion.sim.causal_motion_baselines import fit_motion, predict_motion

    q = np.zeros((2, 7, 6), np.float32)
    q[:, :, 0] = np.arange(7)
    fit = fit_motion(q, 1, include_history=False)
    assert fit["rank"] == 2
    probe = q.copy()
    probe[:, :, 4] = 19
    pred = predict_motion(fit, probe, 1, include_history=False)
    np.testing.assert_allclose(
        pred["residual"] - pred["absolute"], pred["projection_gap"], atol=1e-10
    )
    np.testing.assert_allclose(pred["projection_gap"][:, :, 4], 19)
    np.testing.assert_allclose(pred["projection_gap"][:, :, :4], 0, atol=1e-10)


def test_full_rank_motion_and_opening_ambiguity():
    from kedalion.sim.causal_motion_baselines import fit_motion, predict_motion, twin_opening_floor

    q = trajectories(groups=12)
    fit = fit_motion(q, 0, include_history=True)
    pred = predict_motion(fit, q, 0, include_history=True)
    assert fit["rank"] == 13
    np.testing.assert_allclose(pred["residual"], pred["absolute"], atol=1e-10)
    np.testing.assert_allclose(pred["velocity"][:, 2:], q[:, 3:], atol=2e-5)
    np.testing.assert_array_equal(pred["velocity"][:, 0], q[:, 0])
    lower = twin_opening_floor(q, 0)
    midpoint = (q[::2, 1].astype(float) + q[1::2, 1]) / 2
    np.testing.assert_allclose((abs(q[::2, 1] - midpoint) + abs(q[1::2, 1] - midpoint)) / 2, lower)
    bad = q.copy()
    bad[1, 0, 1] += 1
    with pytest.raises(ValueError, match="opening"):
        twin_opening_floor(bad, 0)


@pytest.mark.parametrize("bad", ["horizon", "negative", "shape", "empty", "precision", "nan"])
def test_invalid_episode_or_horizon_refuses(bad):
    from kedalion.sim.causal_motion_baselines import forecast_rows

    q, h = trajectories(), 0
    if bad == "horizon":
        h = q.shape[1] - 1 + 1
    if bad == "negative":
        h = -1
    if bad == "shape":
        q = q[:, :, :3]
    if bad == "empty":
        q = q[:0]
    if bad == "precision":
        q = q.astype(float)
    if bad == "nan":
        q[0, -1, 0] = np.nan
    with pytest.raises(ValueError):
        forecast_rows(q, h, include_history=True)
