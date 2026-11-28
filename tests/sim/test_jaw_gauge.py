"""Known geometric controls for the model-only tip aperture measurement."""

from math import pi

import mujoco
import numpy as np
import pytest


def test_contact_geometry_subtracts_both_tip_radii_and_refuses_a_false_tangency():
    from kedalion.sim.jaw_gauge import surface_gap, tangent_center

    a, b = np.array([0.0, 0.0, 0.0]), np.array([9.0, 0.0, 0.0])
    assert surface_gap(a, b, 1.0, 2.0) == 6
    np.testing.assert_array_equal(tangent_center(a, b, 1.0, 2.0, 6.0), [4.0, 0.0, 0.0])
    with pytest.raises(ValueError):
        tangent_center(a, b, 1.0, 2.0, 5.0)
    for radius in [0, -1, np.inf, np.nan]:
        with pytest.raises(ValueError):
            surface_gap(a, b, radius, 2.0)
    with pytest.raises(ValueError):
        surface_gap(a, [1, 2], 1, 2)


def test_crossing_grid_keeps_exact_endpoints_monotone_or_reversed_and_all_roots():
    from kedalion.sim.jaw_gauge import angle_grid, crossing_angles

    grid = angle_grid(0.0, 1.0, 0.3)
    np.testing.assert_allclose(grid, [0, 0.3, 0.6, 0.9, 1])
    assert len(set(grid)) == len(grid)
    assert crossing_angles(np.array([0.0, 0.5, 1.0]), lambda x: x - 0.5) == [0.5]
    np.testing.assert_allclose(
        crossing_angles(grid, lambda x: (x - 0.35) * (0.75 - x)), [0.35, 0.75]
    )
    assert crossing_angles(grid, lambda x: x + 2) == []
    assert crossing_angles(grid, lambda x: -x) == [0]
    for bad in [0.0, np.inf, np.nan, -1.0]:
        with pytest.raises(ValueError):
            angle_grid(0.0, 1.0, bad)
    with pytest.raises(ValueError):
        crossing_angles(grid, lambda x: np.nan)


def test_model_tip_aperture_is_invariant_under_upstream_rotation(so101_xml):
    from kedalion.sim.jaw_gauge import GaugeModel

    probe = GaugeModel(so101_xml, diameter_m=0.058)
    low, high = probe.jaw_range
    direct = probe.tip_geometry((low + high) / 2)
    tilted = probe.tip_geometry((low + high) / 2, body_angles=(0.2, -0.3, 0.3, 0.2, pi / 8))
    a, b = direct["surface_gaps_m"], tilted["surface_gaps_m"]
    assert a.shape == b.shape == (3, 3)
    np.testing.assert_allclose(a, b, rtol=0, atol=2e-15)
    assert not np.allclose(direct["gripperframe_m"], tilted["gripperframe_m"])
    assert not np.allclose(
        probe.tip_geometry(low)["surface_gaps_m"], probe.tip_geometry(high)["surface_gaps_m"]
    )
    with pytest.raises(ValueError):
        probe.tip_geometry(high + 1)
    with pytest.raises(ValueError):
        probe.tip_geometry(low, body_angles=(0, 0, np.nan, 0, 0))


def test_native_probe_matches_analytic_or_absent_without_changing_arm_posture(so101_xml):
    from kedalion.sim.jaw_gauge import GaugeModel

    probe = GaugeModel(so101_xml, diameter_m=0.058)
    initial = probe.tip_geometry(probe.jaw_range[0])
    point = initial["fixed_centers_m"][0] + [0.03, 0.0, 0.0]
    ds = probe.probe_gauge(probe.jaw_range[0], point)
    assert ds["gauge_present"]
    for side in ("fixed", "moving"):
        for i, tip in enumerate(initial[side + "_centers_m"]):
            item = next(x for x in ds[side] if x["name"] == f"{side}_jaw_sph_tip{i + 1}")
            expected = np.linalg.norm(tip - point) - initial[side + "_radii_m"][i] - 0.029
            assert item["distance_m"] == pytest.approx(expected, abs=2e-14)
        assert any(x["type"] == int(mujoco.mjtGeom.mjGEOM_MESH) for x in ds[side])
    assert probe.probe_gauge(probe.jaw_range[0], None) == {
        "gauge_present": False,
        "fixed": None,
        "moving": None,
    }
    after = probe.tip_geometry(probe.jaw_range[0])
    np.testing.assert_array_equal(initial["surface_gaps_m"], after["surface_gaps_m"])


def test_offline_width_report_binds_grid_and_all_signed_probe_placements(tmp_path, so101_xml):
    import json
    from pathlib import Path

    from kedalion.sim.jaw_gauge_report import main

    root = Path(__file__).resolve().parents[2]
    dest = tmp_path / "gauge.json"
    args = ["--root", str(root), "--diameter-mm", "58", "--out", str(dest)]
    assert main(args) == 0
    first = dest.read_bytes()
    report = json.loads(first)
    assert report["scope"] == "SIMULATION_ONLY" and report["deployment_permission"] == "NONE"
    assert report["model"]["engine"]["mujoco_version"] == "3.17.0"
    grid = report["samples"]
    assert len(grid) > 2
    angles = [s["angle_rad"] for s in grid]
    assert [angles[0], angles[-1]] == report["jaw_range_rad"]
    assert all(
        0 < b - a <= np.deg2rad(report["encoder_step_deg"]) + 1e-15
        for a, b in zip(angles[:-1], angles[1:], strict=True)
    )
    assert all(np.asarray(s["surface_gaps_m"]).shape == (3, 3) for s in grid)
    assert [c["tip_number"] for c in report["pairs"]] == [1, 2, 3]
    for i, c in enumerate(report["pairs"]):
        delta = np.array([s["surface_gaps_m"][i][i] - 0.058 for s in grid])
        brackets = sum(x * y < 0 for x, y in zip(delta[:-1], delta[1:], strict=True)) + sum(
            delta == 0
        )
        assert len(c["crossings"]) == brackets
        for crossing in c["crossings"]:
            assert set(crossing["probes"]) == {
                "tangent",
                "half_width_toward_moving",
                "full_width_toward_fixed",
                "absent",
            }
            assert crossing["probes"]["absent"]["fixed"] is None
            assert crossing["probes"]["absent"]["moving"] is None
            tangent = crossing["probes"]["tangent"]
            for side in ("fixed", "moving"):
                named = next(x for x in tangent[side] if x["name"] == f"{side}_jaw_sph_tip{i + 1}")
                assert abs(named["distance_m"]) <= 2e-14
    assert main(args) == 2 and dest.read_bytes() == first
    failpath = tmp_path / "invalid.json"
    assert main(["--root", str(root), "--diameter-mm", "nan", "--out", str(failpath)]) == 2
    assert not failpath.exists()
