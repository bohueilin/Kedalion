"""Uniform orientation samples and predeclared held-out case selection for the sphere study."""

import mujoco
import numpy as np
import pytest


def test_uniform_draws_are_seeded_unit_quaternions_with_consistent_sign():
    from kedalion.sim.gauge_orientation_survey import rotation_matrix, rotations

    seed = 1904
    q = rotations(seed, 24)
    raw = np.random.default_rng(seed).normal(size=(24, 4))
    expected = raw / np.linalg.norm(raw, axis=1, keepdims=True)
    expected[expected[:, 0] < 0] *= -1
    np.testing.assert_array_equal(q, expected)
    probe = np.array([0.5, 0.5, 0.5, 0.5])
    ref = np.empty(9)
    mujoco.mju_quat2Mat(ref, probe)
    np.testing.assert_allclose(rotation_matrix(probe), ref.reshape(3, 3), atol=1e-15)
    for bad in ([0, 0, 0, 0], [2, 0, 0, 0], [np.nan, 0, 0, 0]):
        with pytest.raises(ValueError):
            rotation_matrix(bad)


def test_heldout_selection_keeps_touching_separate_and_uses_only_archive_order():
    from kedalion.sim.gauge_orientation_survey import select_cases

    ids = np.arange(10)
    minima = np.array([1.0, -1.0, 2.0, -5.0, 0.0, 0.5, 0.0, -0.25, 0.9, -10.0])
    assert select_cases(ids, minima, held_start=5, max_each=1) == {
        "disjoint": [5],
        "intersecting": [7],
    }
    assert select_cases(ids, minima, held_start=5, max_each=4) == {
        "disjoint": [5, 8],
        "intersecting": [7, 9],
    }
    assert select_cases(ids, minima * 0, held_start=5, max_each=4) == {
        "disjoint": [],
        "intersecting": [],
    }
    for invalid in (ids[::-1], np.array([0, 1, 2, 3, 3, 5, 6, 7, 8, 9])):
        with pytest.raises(ValueError):
            select_cases(invalid, minima, held_start=5, max_each=2)
    with pytest.raises(ValueError):
        select_cases(ids, minima + np.nan, held_start=5, max_each=2)


def test_reorienting_existing_fixture_agrees_with_separately_compiled_named_layout(so101_xml):
    from kedalion.sim.bimanual_custody import CustodyPlant, orientation
    from kedalion.sim.gauge_orientation_survey import set_receiver_rotation

    center = np.array([0.36, 0.014, 0.21])
    axis = np.array([0.4, 0.15, -0.8])
    source = CustodyPlant(so101_xml, 0.55, center, axis, "coincident", diameter=0.058, mass=0.12)
    before = source.layout_report()
    for layout in ("across_minus", "vertical_plus", "coincident"):
        r = orientation(layout, axis)
        set_receiver_rotation(source, r)
        direct = CustodyPlant(so101_xml, 0.55, center, axis, layout, diameter=0.058, mass=0.12)
        expected = direct.layout_report()
        got = source.layout_report()
        np.testing.assert_allclose(
            got["signed_distances_m"], expected["signed_distances_m"], rtol=0, atol=5e-13
        )
        assert got["overlap_pairs"] == expected["overlap_pairs"]
        for a, b in zip(source.groups[:2], direct.groups[:2], strict=True):
            np.testing.assert_allclose(
                source.data.geom_xpos[a], direct.data.geom_xpos[b], rtol=0, atol=2e-15
            )
    np.testing.assert_allclose(
        before["signed_distances_m"],
        source.layout_report()["signed_distances_m"],
        rtol=0,
        atol=2e-15,
    )
    with pytest.raises(ValueError):
        set_receiver_rotation(source, np.diag([1.0, -1.0, 1.0]))
