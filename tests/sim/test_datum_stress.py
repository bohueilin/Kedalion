"""Model-world bookkeeping for the gripperframe observation stress study."""

import numpy as np
import pytest


def points():
    current = np.array([[[0.12, 0.2, 0.3], [-0.2, -0.3, 0.1]]])
    return current, np.tile(np.eye(3), (1, 2, 1, 1)), np.array([[0, 0, 0], [0, -0.4, 0]])


def test_all_signed_cases_are_distinct_and_counted():
    from kedalion.sim.datum_stress import CASES

    assert len(CASES) == len(set(CASES)) == 43
    assert set(CASES) >= {
        "exact",
        "translation_donor",
        "translation_receiver",
        "translation_both",
        "basis_consistent",
        "basis_misread",
        "wrong_sign",
    }
    for family in ("body", "base"):
        assert len([case for case in CASES if case.startswith(family + "_")]) == 18


@pytest.mark.parametrize(
    "case", ["translation_donor", "translation_receiver", "translation_both", "basis_consistent"]
)
def test_change_from_an_episode_anchor_cancels_constant_offsets_and_consistent_basis(case):
    from kedalion.sim.datum_stress import measure_points, relative_signal

    initial, rot, bases = points()
    now = initial + np.array([[[0.006, 0.012, 0.003], [0.001, -0.004, 0.002]]])
    a = measure_points(case, initial, rot, bases)
    b = measure_points(case, now, rot, bases)
    actual = relative_signal(case, b, a)
    wanted = (now[:, 0] - initial[:, 0]) - (now[:, 1] - initial[:, 1])
    np.testing.assert_allclose(actual, wanted, atol=2e-16)
    if case == "basis_consistent":
        assert not np.array_equal(a, initial)


def test_planted_coordinate_and_sign_mistakes_change_direction():
    from kedalion.sim.datum_stress import measure_points, points_in_model_frame, relative_signal

    start, orient, base = points()
    now = start.copy()
    now[:, 0, 0] += 0.01
    for case, direction in [
        ("exact", [0.01, 0, 0]),
        ("basis_misread", [0, 0.01, 0]),
        ("wrong_sign", [-0.01, 0, 0]),
    ]:
        a = measure_points(case, start, orient, base)
        b = measure_points(case, now, orient, base)
        np.testing.assert_allclose(relative_signal(case, b, a), [direction], atol=1e-15)
        np.testing.assert_allclose(points_in_model_frame(case, b), now, atol=1e-15)


def test_body_fixed_offset_rotates_with_the_site_and_receiver_is_independent():
    from kedalion.sim.datum_stress import measure_points, relative_signal

    p, rot, bases = points()
    turned = rot.copy()
    turned[:, 0] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
    initial = measure_points("body_opposed_x_plus", p, rot, bases)
    observed = measure_points("body_opposed_x_plus", p, turned, bases)
    np.testing.assert_allclose(initial - p, [[[0.015, 0, 0], [-0.015, 0, 0]]], atol=1e-16)
    np.testing.assert_allclose(observed - p, [[[0, 0.015, 0], [-0.015, 0, 0]]], atol=1e-16)
    np.testing.assert_allclose(
        relative_signal("body_opposed_x_plus", observed, initial), [[-0.015, 0.015, 0]], atol=1e-16
    )


def test_base_rotation_uses_its_actual_pivot_and_signed_angle():
    from kedalion.sim.datum_stress import measure_points

    p, rot, bases = points()
    p[:, 1] = bases[1] + np.array([0.1, 0, 0])
    observed = measure_points("base_receiver_z_minus", p, rot, bases)
    theta = np.deg2rad(-2)
    np.testing.assert_allclose(observed[:, 0], p[:, 0])
    np.testing.assert_allclose(
        observed[:, 1], bases[1] + [[0.1 * np.cos(theta), 0.1 * np.sin(theta), 0]]
    )
    p[:, 1] = bases[1]
    np.testing.assert_equal(measure_points("base_receiver_z_minus", p, rot, bases), p)


def test_all_four_conditional_point_errors_contribute_to_the_relative_signal():
    from kedalion.sim.datum_stress import relative_signal

    # Construct the four extremal point errors in one common reference frame.
    one = np.array([0.015, 0, 0])
    before = np.array([[-one, one]])
    now = -before
    np.testing.assert_equal(relative_signal("exact", now, before), [[0.06, 0, 0]])


def test_refuses_unknown_case_or_malformed_native_geometry():
    from kedalion.sim.datum_stress import measure_points

    p, rot, bases = points()
    with pytest.raises(ValueError, match="case"):
        measure_points("unknown", p, rot, bases)
    for xyz, r, b in [
        (p[0], rot, bases),
        (p, rot[0], bases),
        (p, rot, np.ones((2, 2))),
        (p * np.nan, rot, bases),
    ]:
        with pytest.raises(ValueError, match="geometry"):
            measure_points("exact", xyz, r, b)


def test_anchor_roster_cannot_be_broadcast_from_another_episode():
    from kedalion.sim.datum_stress import relative_signal

    p, _, _ = points()
    two = np.repeat(p, 2, axis=0)
    with pytest.raises(ValueError, match="paired"):
        relative_signal("exact", two, p)
