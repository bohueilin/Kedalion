"""Metric depth and whole-frame color association on generated CPU rasters."""

import mujoco
import numpy as np
import pytest

from kedalion.sim.virtual_stereo import VirtualCamera

pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")

DONOR = (244, 37, 201)
RECEIVER = (12, 233, 219)
BG = (25, 29, 32)
KEY = {"donor": DONOR, "receiver": RECEIVER}


def test_whole_image_centroid_without_any_projection_or_box():
    from kedalion.sim.marker_raster import detect_markers

    img = np.zeros((19, 23, 3), dtype=np.uint8)
    img[3, 17] = img[4, 17] = img[5, 18] = DONOR
    report = detect_markers(img, KEY)
    assert report["receiver"] == {"status": "MISSING", "components": 0, "pixels": 0, "uv": None}
    assert report["donor"]["status"] == "UNIQUE"
    assert report["donor"]["components"] == 1 and report["donor"]["pixels"] == 3
    np.testing.assert_allclose(report["donor"]["uv"], [(17 + 17 + 18) / 3, 4])
    img[13:15, 12:14] = DONOR
    donor = detect_markers(img, KEY)["donor"]
    assert donor == {"status": "AMBIGUOUS", "components": 2, "pixels": 7, "uv": None}


def _camera():
    return VirtualCamera.look_at((0, -2, 0), (0, 0, 0), (0, 0, 1), (41, 31), (20, 20), (20, 15))


def test_native_scene_depth_hides_a_sphere_and_nearer_marker_reappears():
    from kedalion.sim.marker_raster import detect_markers, render_cpu

    model = mujoco.MjModel.from_xml_string(
        '<mujoco><worldbody><geom type="sphere" group="2" size=".3" rgba="1 .5 0 1"/>'
        '<geom type="sphere" group="3" size="1.5" rgba=".1 0 0 1"/></worldbody></mujoco>'
    )
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    # The large group-3 collision proxy has no visual effect.
    hidden = render_cpu(model, data, _camera(), [((0, 0.25, 0), 0.12, DONOR)], BG)
    assert hidden.shape == (31, 41, 3) and hidden.dtype == np.uint8
    assert tuple(hidden[15, 20]) == (255, 128, 0)
    assert detect_markers(hidden, KEY)["donor"]["status"] == "MISSING"
    visible = render_cpu(model, data, _camera(), [((0, -0.65, 0), 0.12, DONOR)], BG)
    assert tuple(visible[15, 20]) == DONOR
    assert detect_markers(visible, KEY)["donor"]["uv"] == [20.0, 15.0]


def test_sphere_depth_orders_two_markers_independently_of_draw_order():
    from kedalion.sim.marker_raster import render_cpu

    model = mujoco.MjModel.from_xml_string("<mujoco/>")
    data = mujoco.MjData(model)
    items = [((0, -0.4, 0), 0.12, DONOR), ((0, 0.4, 0), 0.12, RECEIVER)]
    a = render_cpu(model, data, _camera(), items, BG)
    b = render_cpu(model, data, _camera(), list(reversed(items)), BG)
    np.testing.assert_array_equal(a, b)
    assert tuple(a[15, 20]) == DONOR


@pytest.mark.parametrize("case", ["duplicate_key", "wrong_channels", "float", "invalid_key"])
def test_invalid_rgb_evidence_refuses(case):
    from kedalion.sim.marker_raster import detect_markers

    img = np.zeros((4, 5, 3), dtype=np.uint8)
    key = KEY
    if case == "duplicate_key":
        key = {"one": DONOR, "two": DONOR}
    elif case == "wrong_channels":
        img = img[:, :, :2]
    elif case == "float":
        img = img.astype(float)
    elif case == "invalid_key":
        key = {"donor": [-1, 0, 0]}
    with pytest.raises(ValueError):
        detect_markers(img, key)
