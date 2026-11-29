"""Balanced, visually identical twins have exactly zero ridge information about their sign."""

import numpy as np
import pytest


def test_identical_signed_pairs_have_the_exact_zero_ridge_optimum():
    from kedalion.bringup.pixel_prefix_contrasts import fit_probe

    rng = np.random.default_rng(1198)
    x = np.repeat(rng.normal(size=(12, 21)), 2, axis=0)
    fit = fit_probe(x)
    np.testing.assert_array_equal(fit["weight"], np.zeros(x.shape[1]))
    assert fit["intercept"] == 0


def test_nonrepresentable_standardization_refuses_without_nonfinite_weights():
    from kedalion.bringup.pixel_prefix_contrasts import fit_probe

    values = np.finfo(float).max * np.array([[-1, -1], [1, 1], [-1, 1], [1, -1]])
    with np.errstate(all="raise"), pytest.raises(ValueError, match="standardization"):
        fit_probe(values)


def test_predict_probe_handles_unique_features_and_refuses_invalid_parameters():
    from kedalion.bringup.pixel_prefix_contrasts import fit_probe, predict_probe

    x = np.array([[-1.0, 0.0], [1.0, 0.0], [-2.0, 3.0], [2.0, 3.0]])
    fit = fit_probe(x)
    expected = np.sum((x - fit["mean"]) / fit["scale"] * fit["weight"], axis=1)
    np.testing.assert_allclose(predict_probe(x, fit), expected, atol=1e-14)
    for replacement in ({"scale": [0, 1]}, {"weight": [np.nan, 1]}, {"intercept": np.inf}):
        with pytest.raises(ValueError, match="parameters"):
            predict_probe(x, fit | replacement)
    with pytest.raises(ValueError, match="feature"):
        predict_probe(x[:, :1], fit)
