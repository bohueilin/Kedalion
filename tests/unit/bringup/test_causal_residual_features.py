"""Simulation study features must use only earlier observed positions and real training targets."""

import numpy as np
import pytest

ACTIVE = [0, 1, 2, 6, 7, 8]
STATIC = [3, 4, 5, 9, 10, 11]


def samples():
    ids = np.array([[e, t] for e in (0, 1) for t in range(5)], np.int64)
    q = np.zeros((10, 12), np.float32)
    for i, (e, t) in enumerate(ids):
        q[i, ACTIVE] = e * 100 + 2 * t
    y = q.copy()
    y[:, ACTIVE] += 1
    return ids, q, y


def test_scales_use_only_actual_within_episode_actions_and_prior_positions():
    from kedalion.bringup.causal_residual_features import previous_differences, train_scales

    ids, q, y = samples()
    s = train_scales(ids, q, y, [0], 4)
    v = previous_differences(ids, q, [0])
    assert s["velocity_samples"] == 8 and s["valid_residual_samples"] == 28
    assert s["action_rms"] == pytest.approx(
        [np.sqrt((5 + 4 * 9 + 3 * 25 + 2 * 49) / 14) if j in ACTIVE else 0 for j in range(12)]
    )
    assert s["velocity_rms"] == [2.0] * 6
    assert np.array_equal(v[[0, 5]], np.zeros((2, 6), np.float32))
    assert np.all(v[[1, 2, 3, 4, 6, 7, 8, 9]] == 2)
    q[3, ACTIVE] += 1
    assert np.array_equal(previous_differences(ids, q, [0])[:3], v[:3])


def test_history_replaces_only_originally_constant_normalized_slots_and_keeps_raw_anchor():
    from kedalion.bringup.causal_residual_features import history_state

    x = np.zeros((2, 12), np.float32)
    x[:, ACTIVE] = 3
    v = np.array([[0] * 6, [2] * 6], np.float32)
    z = history_state(x, v, np.full(6, 2, np.float32), 1e-8)
    assert np.array_equal(z[:, ACTIVE], x[:, ACTIVE]) and np.array_equal(
        x[:, STATIC], np.zeros((2, 6))
    )
    assert np.array_equal(z[0, STATIC], np.zeros(6)) and np.array_equal(z[1, STATIC], np.ones(6))
    x[1, 5] = 0.002
    with pytest.raises(ValueError, match="constant"):
        history_state(x, v, np.ones(6, np.float32), 1e-8)


@pytest.mark.parametrize(
    "fault",
    [
        "future_index",
        "missing",
        "swapped_episode",
        "state_nan",
        "wrong_dtype",
        "moving_static",
        "wrong_groups",
        "padding_only",
    ],
)
def test_scales_refuse_untrustworthy_original_or_padding_contract(fault):
    from kedalion.bringup.causal_residual_features import train_scales

    ids, q, y = samples()
    g = [0]
    h = 4
    if fault == "future_index":
        ids[1, 1] = 2
    if fault == "missing":
        ids = ids[:-1]
        q = q[:-1]
        y = y[:-1]
    if fault == "swapped_episode":
        ids[:5, 0] = 1
    if fault == "state_nan":
        q[3, 2] = np.nan
    if fault == "wrong_dtype":
        q = q.astype(float)
    if fault == "moving_static":
        y[3, 4] += 1
    if fault == "wrong_groups":
        g = [44]
    if fault == "padding_only":
        h = 6
    with pytest.raises(ValueError):
        train_scales(ids, q, y, g, h)


@pytest.mark.parametrize(
    "fault", ["nan", "negative", "short", "wrong_width", "zero_eps", "boolean_eps"]
)
def test_history_refuses_missing_measured_inputs(fault):
    from kedalion.bringup.causal_residual_features import history_state

    x = np.zeros((3, 12), np.float32)
    v = np.ones((3, 6), np.float32)
    s = np.ones(6, np.float32)
    e = 1e-8
    if fault == "nan":
        v[1, 1] = np.nan
    if fault == "negative":
        s[2] = -1
    if fault == "short":
        v = v[:-1]
    if fault == "wrong_width":
        x = x[:, :6]
    if fault == "zero_eps":
        e = 0
    if fault == "boolean_eps":
        e = True
    with pytest.raises(ValueError):
        history_state(x, v, s, e)
