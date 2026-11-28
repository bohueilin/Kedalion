"""Ideal projected correspondences in a named right/down/forward camera basis."""

import mujoco
import numpy as np
import pytest


def camera(center=(0, -2, 0), target=(0, 0, 0), up=(0, 0, 1)):
    from kedalion.sim.virtual_stereo import VirtualCamera

    return VirtualCamera.look_at(center, target, up, (640, 480), (480, 480), (319.5, 239.5))


def test_right_down_forward_against_a_native_mujoco_camera_and_known_axes():
    cam = camera()
    model = mujoco.MjModel.from_xml_string(
        '<mujoco><worldbody><camera name="anchor" pos="0 -2 0" '
        'xyaxes="1 0 0 0 0 1"/></worldbody></mujoco>'
    )
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    point = np.array([0.2, 0, 0.1])
    native = data.camera("anchor")
    native_xyz = native.xmat.reshape(3, 3).T @ (point - native.xpos)
    # Native frame has +Y upwards, -Z forwards; image v increases downwards.
    expected = np.array([319.5, 239.5]) + 480 * np.array([native_xyz[0], -native_xyz[1]]) / (
        -native_xyz[2]
    )
    np.testing.assert_allclose(cam.project(point), [367.5, 215.5])
    np.testing.assert_allclose(cam.project(point), expected)
    delta = point - np.array([0, -2, 0])
    np.testing.assert_allclose(cam.ray(expected), delta / np.linalg.norm(delta))


def test_single_view_and_coincident_views_do_not_identify_depth():
    from kedalion.sim.virtual_stereo import triangulate

    cam = camera()
    origin = np.array([0, -2, 0])
    direction = np.array([0.2, 1, 0.1])
    first = cam.project(origin + direction)
    second = cam.project(origin + 3 * direction)
    np.testing.assert_allclose(first, second)
    for cams, pixels in [([cam], [first]), ([cam, cam], [first, second])]:
        result = triangulate(cams, pixels)
        assert result["status"] == "UNOBSERVABLE"
        assert result["position_m"] is None


def test_two_offsets_recover_off_axis_known_world_point_and_local_rotation_changes_depth():
    from kedalion.sim.virtual_stereo import triangulate

    cams = [camera((-1, -2, 1)), camera((1, -2, 1))]
    p = np.array([0.22, -0.4, 0.15])
    pixels = [c.project(p) for c in cams]
    exact = triangulate(cams, pixels)
    assert exact["status"] == "RECONSTRUCTED" and exact["rank"] == 3
    np.testing.assert_allclose(exact["position_m"], p, atol=1e-12)
    rounded = [np.rint(uv) for uv in pixels]
    correct = triangulate(cams, rounded)
    perturbed = triangulate([cams[0], cams[1].rotated_local_y(1.0)], rounded)
    assert 0 < correct["acute_ray_angle_deg"] < 90
    assert np.linalg.norm(np.array(perturbed["position_m"]) - p) > np.linalg.norm(
        np.array(correct["position_m"]) - p
    )


def test_offscreen_and_behind_observations_keep_explicit_status():
    from kedalion.sim.virtual_stereo import triangulate

    a, b = camera(), camera((1, -2, 0))
    assert a.project([0, -3, 0]) is None
    assert triangulate([a, b], [None, None])["status"] == "BEHIND_CAPTURE"
    result = triangulate([a, b], [[-0.5, 20], [100, 100]])
    assert result["status"] == "OUTSIDE_IMAGE" and result["position_m"] is None


@pytest.mark.parametrize(
    ("center", "target", "up"),
    [
        ((0, 0, 0), (0, 0, 0), (0, 0, 1)),
        ((0, 0, 4), (0, 0, 0), (0, 0, 1)),
        ((0, -2, float("nan")), (0, 0, 0), (0, 0, 1)),
    ],
)
def test_collapsed_or_nonfinite_camera_basis_refuses(center, target, up):
    with pytest.raises(ValueError):
        camera(center, target, up)
