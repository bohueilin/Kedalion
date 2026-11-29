"""Observable aperture identity, substitution and missingness in normalized pixels."""

import importlib.util

import numpy as np
import pytest

from kedalion.sim.dock_pixels import png_bytes


def reader():
    name = "kedalion.sim.interface_witness"
    assert importlib.util.find_spec(name) is not None, "registered pixel observer missing"
    return __import__(name, fromlist=["read_top"])


def drawing(site, *, turn=False, copy=False, erase=None, shift=0, corrupt=False):
    image = np.full((120, 160, 3), 27, np.uint8)

    def point(x, y):
        return (80 - x, 60 - y) if turn else (80 + x, 60 + y)

    def dot(x, y, color):
        u, v = point(x, y)
        image[v - 1 : v + 2, u - 1 : u + 2] = color

    for i, (x, y) in enumerate([(-48, -24), (48, -24), (-48, 24), (48, 24)]):
        if erase != i:
            dot(x + (8 if corrupt and i == 3 else 0), y, (100 + i, 50, 210))
    for s, x in enumerate((-24, 24)):
        u, v = point(x, 0)
        yy, xx = np.ogrid[:120, :160]
        if erase != "collar" or s != site:
            radius = (xx - u) ** 2 + (yy - v) ** 2
            image[(25 <= radius) & (radius <= 49)] = (
                (190, 150, 40) if s == 0 or copy else (150, 150, 150)
            )
        if s == site:
            if erase != "axis":
                dot(x + shift, 0, (44, 182, 114))
            dot(x + 14, 0, (28, 172, 226))
            dot(x + 20 + shift, 0, (236, 58, 156))
    return png_bytes(image)


def receipt(ref, ep):
    machine = reader()
    return machine.compare(machine.read_top(ref), machine.read_top(ep))


def test_independent_rotation_preserves_registered_site_and_angle():
    r = receipt(drawing(0), drawing(0, turn=True))
    assert (r["identity"], r["local_finish"], r["angle"]["status"]) == (
        "TARGET",
        "MATCH",
        "INSIDE",
    )
    assert r["mechanical_engagement"] == r["retention"] == "UNOBSERVED"


def test_copied_collar_can_fool_local_comparison_but_not_reference_registration():
    r = receipt(drawing(0), drawing(1, turn=True, copy=True))
    assert (r["identity"], r["local_finish"]) == ("OTHER", "MATCH")


@pytest.mark.parametrize("options", [{"erase": 2}, {"erase": "collar"}, {"corrupt": True}])
def test_absent_or_inconsistent_registration_abstains(options):
    assert receipt(drawing(0), drawing(0, **options))["identity"] == "ABSTAIN"


@pytest.mark.parametrize("options", [{"erase": "axis"}, {"shift": 4}])
def test_missing_or_displaced_article_withholds_aperture_association(options):
    assert receipt(drawing(0), drawing(0, **options))["identity"] == "ABSTAIN"


def test_missing_reference_selector_cannot_be_replaced_by_episode_color():
    assert receipt(drawing(0, erase="axis"), drawing(0))["identity"] == "ABSTAIN"


def test_visible_stub_motion_keeps_quantization_interval():
    machine = reader()
    im = np.full((120, 160, 3), 27, np.uint8)
    im[95:98, 23:26] = (28, 172, 226)
    im[85:88, 79:82] = (44, 182, 114)
    assert machine.read_side(png_bytes(im)) == {"height_px": 10, "interval_px": [9, 11]}
    im[85:88, 79:82] = 27
    assert machine.read_side(png_bytes(im)) == {"height_px": None, "interval_px": None}


def test_optical_capture_separates_height_from_planar_location():
    name = "kedalion.sim.interface_witness_study"
    assert importlib.util.find_spec(name) is not None, "study capture missing"
    study = __import__(name, fromlist=["top"])
    camera = (0.0, 1.0, 0.0, 0.0)
    first = study.top(camera, 0, "target", 0.0)
    assert study.top(camera, 0, "same_site_insert", 0.0) == first
    assert study.top(camera, 0, "raised_optical_twin", 0.0) == first
    assert study.top(camera, 0, "other_copy", 0.0) != first
    assert reader().read_side(study.side(1.125))["height_px"] == 18


def test_changed_parent_observation_is_refused_before_use(tmp_path):
    name = "kedalion.sim.interface_witness_study"
    assert importlib.util.find_spec(name) is not None, "study source binder missing"
    study = __import__(name, fromlist=["checked_bytes"])
    path = tmp_path / "stream"
    path.write_bytes(b"edited")
    with pytest.raises(ValueError, match="digest"):
        study.checked_bytes(path, "0" * 64)


def test_four_visible_collinear_datum_marks_cannot_register_a_plane():
    image = np.full((120, 160, 3), 27, np.uint8)
    for i, x in enumerate((20, 100, 40, 120)):
        image[59:62, x - 1 : x + 2] = (100 + i, 50, 210)
    yy, xx = np.ogrid[:120, :160]
    for x, color in [(50, (190, 150, 40)), (90, (150, 150, 150))]:
        radius = (xx - x) ** 2 + (yy - 60) ** 2
        image[(25 <= radius) & (radius <= 49)] = color
    image[59:62, 49:52] = (44, 182, 114)
    view = reader().read_top(png_bytes(image))
    assert (view["site"], view["state"]) == (None, "DATUM_DEGENERATE")
