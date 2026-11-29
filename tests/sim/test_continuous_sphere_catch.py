import math

import numpy as np
import pytest

from kedalion.sim import continuous_sphere_catch as catch
from kedalion.sim import custody_seating_observer as obs
from kedalion.sim.gauge_orientation_survey import rotation_matrix, rotations
from kedalion.sim.jaw_gauge import GaugeModel, crossing_angles, tangent_center


def anchor(xml):
    gauge = GaugeModel(xml, diameter_m=0.058)
    [angle] = crossing_angles(
        np.linspace(*gauge.jaw_range, 12),
        lambda a: gauge.tip_geometry(a)["surface_gaps_m"][0, 0] - 0.058,
    )
    p = gauge.tip_geometry(angle)
    return angle, tangent_center(
        p["fixed_centers_m"][0],
        p["moving_centers_m"][0],
        p["fixed_radii_m"][0],
        p["moving_radii_m"][0],
        0.058,
    )


def test_one_sphere_continues_through_release_target_and_false_support(so101_xml):
    angle, center = anchor(so101_xml)
    model = catch.CatchPlant(
        so101_xml, angle, center, rotation_matrix(rotations(1904, 512)[256]), 0.12
    )
    target = model.rollout("target", "none", "native")
    sham = model.rollout("stand", "none", "native")
    free = model.rollout("absent", "none", "native")
    assert target["qpos"].shape == (600, 7)
    assert np.array_equal(target["subject"], np.repeat(target["subject"][0], 600))
    for k in ("qpos", "qvel", "time_ns", "pad_normal", "pad_up"):
        assert np.array_equal(target[k], sham[k])
        assert np.array_equal(target[k][:200], free[k][:200])
    assert target["interface_N"][:, 0].max() > 0
    assert not target["interface_N"][:, 1].any()
    assert np.array_equal(target["interface_N"][:, 0], sham["interface_N"][:, 1])
    assert not free["interface_N"].any()
    assert free["qpos"][-1, 2] < target["qpos"][-1, 2]


def test_kick_is_visible_only_after_named_step(so101_xml):
    angle, center = anchor(so101_xml)
    model = catch.CatchPlant(
        so101_xml, angle, center, rotation_matrix(rotations(1904, 512)[256]), 0.12
    )
    a = model.rollout("absent", "none", "native")
    b = model.rollout("absent", "kick", "native")
    for k in ("qpos", "qvel", "time_ns", "pad_normal", "pad_up"):
        assert np.array_equal(a[k][:400], b[k][:400])
    assert not np.array_equal(a["qpos"][400:, 3:], b["qpos"][400:, 3:])
    assert np.flatnonzero(b["applied_torque_z_Nm"]).tolist() == [400]
    assert np.allclose(a["qpos"][:, :3], b["qpos"][:, :3], atol=1e-12, rtol=0)


def test_optical_marker_wrap_backface_and_fixed_camera_dropout():
    center = np.array([0.0, 0.0, 0.0])

    def zquat(a):
        return [math.cos(math.radians(a) / 2), 0, 0, math.sin(math.radians(a) / 2)]

    for angle in (-7.5, 7.5, 179, -179):
        image = catch.marker_reading(center, zquat(angle), center, False)
        assert image["status"] == ("INSIDE" if abs(angle) < 15 else "OUTSIDE")
        delta = math.remainder(angle - image["angle_deg"], 360)
        assert image["offset_min_deg"] <= delta <= image["offset_max_deg"]
        if abs(angle) < 15:
            assert image["angle_deg"] * angle > 0
    assert catch.marker_reading(center, [0, 1, 0, 0], center, False)["status"] == "BACK_FACING"
    assert catch.marker_reading(center + 1, zquat(0), center, False)["status"] == "OUT_OF_VIEW"
    assert catch.marker_reading(center + 1, zquat(0), center, True)["status"] == "INSIDE"


def test_same_subject_positive_observer_control_and_identity_splice():
    def mark(a):
        q = [math.cos(math.radians(a) / 2), 0, 0, math.sin(math.radians(a) / 2)]
        return catch.marker_reading(np.zeros(3), q, np.zeros(3), False)

    readings = [mark(-7.5), mark(7.5)]

    def score(keys, positions, pressure):
        return catch.observe(
            keys, [0, 1], [obs.WITNESSED] * 2, positions, [0, 0], pressure, initial_subject="sphere"
        )

    assert score(["sphere", "sphere"], readings, [1, 1])["cumulative"] == [True] * 4
    assert score(["sphere", "sphere"], readings[::-1], [1, 1])["raw"][-1] == obs.NO_WITNESS
    assert score(["sphere", "sphere"], readings, [0, 0])["raw"][2:] == [obs.NO_WITNESS] * 2
    with pytest.raises(ValueError, match="subject"):
        score(["sphere", "different"], readings, [1, 1])


def test_stage_prefix_from_another_subject_cannot_supply_missing_custody():
    a = {"status": "INSIDE", "angle_deg": 7.5, "offset_min_deg": -1, "offset_max_deg": 1}
    with pytest.raises(ValueError, match="subject"):
        catch.observe(
            ["sphere-A"],
            [1],
            [obs.WITNESSED] * 2,
            [a],
            [0],
            [1],
            initial_subject="sphere-B",
        )
