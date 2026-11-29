"""A generated visit can update a prior fit while preserving weakly informed directions."""

import numpy as np
import pytest

from kedalion.sim.anchored_refit import anchored_path


def data():
    x = np.array([[1.0, 0.0, 0.0], [0.0, 2.0, 0.0], [1.0, 1.0, 0.0], [2.0, 0.0, 0.0]])
    prior = np.arange(9.0).reshape(3, 3)
    y = x @ prior + np.array([[2.0, 1.0, 4.0], [1.0, 5.0, 2.0], [0.0, 1.0, 0.0], [2.0, 1.0, 3.0]])
    return x, y, prior


def test_anchored_update_agrees_with_augmented_rows_and_keeps_unseen_direction():
    x, y, prior = data()
    path = anchored_path(x, y, prior)
    assert path["rank"] == 2
    scale = np.sqrt(np.sum(x * x, axis=0))
    scale[scale == 0] = 1
    z = x / scale
    for label, value in path["coefficients"].items():
        penalty = path["penalty"][label]
        if label == "prior":
            np.testing.assert_array_equal(value, prior)
            assert penalty is None
            continue
        rows = np.vstack([z, np.eye(3) * np.sqrt(penalty)])
        target = np.vstack([y - x @ prior, np.zeros((3, 3))])
        expected = prior + np.linalg.lstsq(rows, target, rcond=None)[0] / scale[:, None]
        np.testing.assert_allclose(value, expected, rtol=1e-12, atol=1e-12)
        np.testing.assert_array_equal(value[-1], prior[-1])
    assert path["penalty"]["unpenalized"] == 0
    assert (
        0 < path["penalty"]["weakest"] <= path["penalty"]["middle"] <= path["penalty"]["strongest"]
    )


def test_units_do_not_change_fitted_actions_or_validation_choice():
    x, y, prior = data()
    units = np.array([0.001, 1000.0, 2.0])
    before = anchored_path(x, y, prior)
    after = anchored_path(x * units, y, prior / units[:, None])
    for label, coef in before["coefficients"].items():
        np.testing.assert_allclose(x @ coef, (x * units) @ after["coefficients"][label], atol=1e-12)


@pytest.mark.parametrize("fault", ["nan", "rank_zero", "empty", "prior_shape", "targets_shape"])
def test_refuses_unusable_training_inputs(fault):
    x, y, prior = data()
    if fault == "nan":
        x[0, 0] = np.nan
    elif fault == "rank_zero":
        x[:] = 0
    elif fault == "empty":
        x, y = x[:0], y[:0]
    elif fault == "prior_shape":
        prior = prior[:1]
    else:
        y = y[:, :2]
    with pytest.raises(ValueError):
        anchored_path(x, y, prior)
