from pathlib import Path

import numpy as np
import pytest

from kedalion.sim.model import bimanual_model

XML = Path("third_party/menagerie/robotstudio_so101/so101.xml")


def test_rotation_about_displaced_center_transforms_receiver_in_donor_coordinates():
    from kedalion.sim.whole_arm_gauge import gauge_transform

    Q = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    pos = np.array([2.0, 3.0, 4.0])
    center = np.array([3.0, 3.0, 4.0])
    orient = Q.copy()
    p, r = gauge_transform(pos, orient, center, Q)
    np.testing.assert_allclose(pos + orient @ p, [3, 2, 4], atol=1e-14)
    np.testing.assert_allclose(orient @ r, Q @ orient, atol=1e-14)
    with pytest.raises(ValueError):
        gauge_transform(pos, orient, center, np.eye(3) * -1)


@pytest.mark.parametrize("mode", ["anchored", "cooperative"])
def test_relative_pose_jacobian_matches_centered_differences_on_full_models(mode):
    from kedalion.sim.whole_arm_gauge import WholeArmFit

    fit = WholeArmFit(bimanual_model(XML, [0, -0.4, 0]), 0.5, 0.058, mode)
    target = (np.array([0.02, -0.01, 0.01]), np.eye(3))
    q = fit.bounds.mean(axis=1) * 0.54
    e, J, *_ = fit.evaluate(q, target)
    assert e.shape == (12,) and J.shape == (12, len(q))
    h = 1e-6
    for k in range(len(q)):
        axis = np.zeros(len(q))
        axis[k] = h
        lo = fit.evaluate(q - axis, target)[0]
        hi = fit.evaluate(q + axis, target)[0]
        np.testing.assert_allclose((hi - lo) / (2 * h), J[:, k], rtol=1e-6, atol=3e-8)


@pytest.mark.parametrize("mode", ["anchored", "cooperative"])
def test_known_full_arm_pose_is_recoverable_in_bounds_from_a_different_start(mode):
    from kedalion.sim.whole_arm_gauge import WholeArmFit

    fit = WholeArmFit(bimanual_model(XML, [0, -0.4, 0]), 0.5, 0.058, mode)
    q = np.linspace(-0.12, 0.16, len(fit.bounds))
    goal = fit.realized(q)
    results = fit.solve(goal, starts=np.array([np.zeros_like(q), q * 0.75]))
    best = results["candidates"][results["best_index"]]
    assert best["numerical_pose_witness"]
    assert best["max_marker_residual_m"] <= np.sqrt(np.finfo(float).eps)
    full = np.asarray(best["model_qpos_rad"])
    assert full.shape == (12,)
    np.testing.assert_array_equal(full[[5, 11]], [0.5, 0.5])
    if mode == "anchored":
        np.testing.assert_array_equal(full[:5], 0)
    assert np.all((full >= fit.model.jnt_range[:, 0]) & (full <= fit.model.jnt_range[:, 1]))


def test_staged_paths_distinguish_recipient_approach_from_donor_withdrawal():
    from kedalion.sim.whole_arm_gauge import phased_path

    a = np.zeros(12)
    a[[5, 11]] = 0.5
    b = a.copy()
    b[:5] = 0.1
    b[6:11] = -0.2
    q, phases = phased_path(a, b, 4)
    assert q.shape == (17, 12)
    np.testing.assert_array_equal(q[[0, 8, 16]], np.stack([a, b, a]))
    np.testing.assert_array_equal(q[4], np.r_[b[:6], a[6:]])
    np.testing.assert_array_equal(q[12], np.r_[a[:6], b[6:]])
    np.testing.assert_array_equal(phases, [0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4])
    np.testing.assert_array_equal(q[::2], phased_path(a, b, 2)[0])


def test_exact_fixture_gap_excludes_current_guard_regardless_of_search_residual():
    from kedalion.sim.whole_arm_gauge import gap_classes

    v = gap_classes(np.array([-0.02, 0, 0.02, 0.04, 0.05]), 0.04)
    assert v["strictly_disjoint"] == [False, False, True, True, True]
    assert v["below_jaw_hold"] == [True, True, True, False, False]
    with pytest.raises(ValueError):
        gap_classes([np.nan], 0.04)
