import math

import numpy as np
import pytest


def test_exact_asymmetric_correspondences_return_the_forward_transform():
    from kedalion.sim.virtual_planar_registration import estimate, project

    local = np.array([[0.2, -0.1], [-0.09, 0.03], [0.04, 0.11]])
    expected = np.array([[0.1, 0.6], [-0.03, 0.31], [-0.11, 0.44]])
    result = estimate(local, expected)
    assert result["yaw_rad"] == pytest.approx(math.pi / 2)
    np.testing.assert_allclose(result["translation_xy_m"], [0, 0.4], atol=2e-16)
    np.testing.assert_allclose(project(local, result), expected, atol=2e-16)
    assert max(result["fit_error_m"]) < 2e-16


def test_common_datum_bias_moves_the_fit_without_changing_its_corner_residuals():
    from kedalion.sim.virtual_planar_registration import estimate, project

    fit = np.array([[0.1, 0.1], [0.1, -0.1], [-0.1, -0.1], [-0.1, 0.1]])
    noisy = fit + [[0.003, 0.002], [0.001, -0.001], [0.002, 0.003], [-0.002, 0.001]]
    original = estimate(fit, noisy)
    delta = np.array([0.003, -0.003])
    biased = estimate(fit, noisy + delta)
    assert biased["yaw_rad"] == pytest.approx(original["yaw_rad"], abs=2e-16)
    np.testing.assert_allclose(biased["fit_error_m"], original["fit_error_m"], atol=2e-16)
    observed = np.array([[0.232, 0.0]])
    np.testing.assert_allclose(project(observed, biased) - project(observed, original), [delta])


def test_duplicate_only_points_and_unidentifiable_rotation_refuse():
    from kedalion.sim.virtual_planar_registration import estimate

    fit = np.array([[1, 0], [0, 1], [-1, 0], [0, -1]])
    for x, y in [(fit, np.zeros((4, 2))), (np.zeros((4, 2)), fit), (fit, fit * [-1, 1])]:
        with pytest.raises(ValueError, match="yaw"):
            estimate(x, y)
    for x, y in [(fit, fit[:2]), (fit[:1], fit[:1]), (fit, fit * np.nan)]:
        with pytest.raises(ValueError, match="correspondences"):
            estimate(x, y)
