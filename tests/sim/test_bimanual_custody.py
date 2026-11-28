"""Counterfactual load support uses matched native states at the donor-withdrawal time."""

import numpy as np
import pytest


def anchor(xml):
    from kedalion.sim.jaw_gauge import GaugeModel, crossing_angles, tangent_center

    m = GaugeModel(xml, diameter_m=0.058)
    [angle] = crossing_angles(
        np.linspace(*m.jaw_range, 12), lambda a: m.tip_geometry(a)["surface_gaps_m"][0, 0] - 0.058
    )
    p = m.tip_geometry(angle)
    a, b = p["fixed_centers_m"][0], p["moving_centers_m"][0]
    return (
        angle,
        tangent_center(a, b, p["fixed_radii_m"][0], p["moving_radii_m"][0], 0.058),
        (b - a) / np.linalg.norm(b - a),
    )


def test_arrangements_preserve_a_rigid_sphere_center_and_name_impossible_coincidence(so101_xml):
    from kedalion.sim.bimanual_custody import LAYOUTS, CustodyPlant, orientation

    q, pos, axis = anchor(so101_xml)
    for name in LAYOUTS:
        rotation = orientation(name, axis)
        np.testing.assert_allclose(rotation.T @ rotation, np.eye(3), atol=1e-15)
        assert np.linalg.det(rotation) == pytest.approx(1, abs=1e-15)
    c = CustodyPlant(so101_xml, q, pos, axis, "coincident", diameter=0.058, mass=0.12)
    layout = c.layout_report()
    assert layout["inter_fixture_pairs"] == 20 * 20
    assert layout["overlap_pairs"] > 0 and not layout["disjoint_collision_surfaces"]
    assert layout["min_inter_fixture_distance_m"] <= 0
    assert layout["max_sphere_distance_change_m"] < 2e-12
    other = CustodyPlant(so101_xml, q, pos, axis, "vertical_plus", diameter=0.058, mass=0.12)
    assert other.layout_report()["max_sphere_distance_change_m"] < 2e-12


def test_native_switches_retain_complete_prewithdrawal_history_and_free_fall(so101_xml):
    from kedalion.sim.bimanual_custody import BRANCHES, CustodyPlant, compare_branches
    from kedalion.sim.jaw_object_support import JawObjectPlant

    q, pos, axis = anchor(so101_xml)
    p = CustodyPlant(so101_xml, q, pos, axis, "vertical_minus", diameter=0.058, mass=0.12)
    traces = {branch: p.rollout(branch, "native", steps=20) for branch in BRANCHES}
    reference = JawObjectPlant(so101_xml, angle=q, diameter=0.058, mass=0.12)
    donor = reference.rollout(pos, p.model.opt.gravity.copy(), "both", friction="native", steps=20)
    for frames in traces.values():
        np.testing.assert_allclose(
            frames["center_after"][:5], donor["center_after"][:5], atol=3e-12, rtol=0
        )
        assert np.all(frames["enabled"][:5] == [True, False])
        assert frames["enabled"][5:10].all()
        assert not frames["normal_force"][~np.repeat(frames["enabled"], 2, axis=1)].any()
    v = traces["neither"]["velocity_after"]
    np.testing.assert_allclose(
        np.diff(v[9:], axis=0),
        np.tile(p.model.opt.gravity * p.model.opt.timestep, (10, 1)),
        atol=2e-13,
        rtol=0,
    )
    metrics = compare_branches(traces, p.model.opt.gravity, p.model.opt.timestep, p.mass)
    assert set(metrics) == set(BRANCHES)
    assert metrics["neither"]["upward_impulse_by_fixture_Ns"] == [0, 0]
    assert metrics["neither"]["vertical_displacement_avoided_vs_neither_m"] == 0
    assert metrics["receiver"]["upward_impulse_by_fixture_Ns"][0] == 0
    assert metrics["donor"]["upward_impulse_by_fixture_Ns"][1] == 0
    assert all(row["post_switch_steps"] == 10 for row in metrics.values())

    # A purportedly matched branch with a different pre-withdrawal state cannot be joined.
    traces["both"]["center_after"][0, 0] += 1e-8
    with pytest.raises(ValueError, match="history"):
        compare_branches(traces, p.model.opt.gravity, p.model.opt.timestep, p.mass)


def test_no_force_or_sensor_input_can_be_borrowed_from_the_other_fixture(so101_xml):
    from kedalion.sim.bimanual_custody import CustodyPlant, compare_branches, orientation

    q, pos, axis = anchor(so101_xml)
    scene = CustodyPlant(so101_xml, q, pos, axis, "across_plus", diameter=0.058, mass=0.15)
    reference = scene.rollout("receiver_from_start", "zero_setting", steps=12)
    assert not reference["enabled"][:, 0].any()
    assert not reference["normal_force"][:, :2].any()
    assert reference["enabled"][:, 1].all()
    with pytest.raises(ValueError):
        scene.rollout("donor", "native", steps=7)
    with pytest.raises(ValueError):
        scene.rollout("receiver_from_start", "guessed", steps=12)
    with pytest.raises(ValueError):
        orientation("across_plus", [0, 0, 1])
    with pytest.raises(ValueError, match="branches"):
        compare_branches(
            {"both": reference}, scene.model.opt.gravity, scene.model.opt.timestep, scene.mass
        )
