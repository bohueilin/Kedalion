import numpy as np
import pytest

from kedalion.sim import custody_seating_observer as obs
from kedalion.sim import dock_pixels as dp
from kedalion.sim.docking_observability import render


def jaw():
    times = list(range(1, 9))
    pads = np.array([[2, 1, 0, 0]] * 2 + [[1, 1, 1, 1]] * 2 + [[0, 0, 1, 1]] * 4)
    y = np.array([0, 0, 0, 0, 0, 0, 0, 1])
    free = np.array([0, 0, 0, 0, 1, 2, 3, 4])
    up = np.column_stack((pads[:, :2].sum(axis=1), pads[:, 2:].sum(axis=1)))
    return dict(times=times, y=y, neither=free, pads=pads, up=up, ballistic_px=4, shared=True)


def angles(values):
    return [dp.decode_png(dp.png_bytes(render((80, 60), 0, a, "directed"))) for a in values]


def test_contact_and_separate_motion_can_witness_both_proxy_cues():
    b = jaw()
    result = obs.jaw_receipt(**b)
    assert result["raw"] == [obs.WITNESSED, obs.WITNESSED, obs.UNAVAILABLE, obs.UNAVAILABLE]
    assert result["cumulative"] == [True, True, False, False]
    # The two integer displacement intervals just touch.
    b["y"][-1] += 1
    assert obs.jaw_receipt(**b)["raw"][1] == obs.NO_WITNESS
    b["y"] = b["neither"]
    assert obs.jaw_receipt(**b)["raw"][1] == obs.NO_WITNESS


@pytest.mark.parametrize("missing", ["y", "pads", "up"])
def test_optional_sensor_dropout_is_explicit(missing):
    b = jaw()
    b[missing] = None
    assert obs.jaw_receipt(**b)["raw"] == [obs.UNAVAILABLE] * 4


def test_no_handover_denominator_when_sources_do_not_share_history_or_time():
    b = jaw()
    assert obs.jaw_receipt(**(b | {"shared": False}))["raw"][1] == obs.INELIGIBLE
    assert obs.jaw_receipt(**(b | {"times": [1] * 8}))["raw"][:2] == [
        obs.UNAVAILABLE,
        obs.UNAVAILABLE,
    ]
    with pytest.raises(ValueError):
        obs.jaw_receipt(**(b | {"pads": b["pads"][:-1]}))


def test_anonymous_side_view_rounding_difference_and_ambiguous_or_missing_marker():
    def receipt(article_rows):
        img = np.zeros((dp.HEIGHT, dp.WIDTH, 3), dtype=np.uint8)
        img[59:62, 29:32] = obs.COLORS["datum"]
        for v in article_rows:
            img[v - 1 : v + 2, 99:102] = obs.COLORS["article"]
        return obs.side_receipt(dp.png_bytes(img))

    assert receipt([59])["height_px_interval"] == [0, 2]
    assert receipt([58])["status"] == "SEPARATE"
    assert receipt([60])["status"] == "COMPATIBLE"
    assert receipt([60, 85])["status"] == "AMBIGUOUS"
    assert receipt([])["status"] == "MISSING"


def test_custody_and_dock_subjects_cannot_be_spliced_for_cumulative_credit():
    a = angles([-7.5, 7.5, -7.5])
    s = [{"status": "COMPATIBLE"}] * 3
    target = {"interface": "seat", "forces": [1, 1, 1]}
    j = obs.jaw_receipt(**jaw())
    d = obs.dock_receipt([0, 1, 2], a, s, target)
    assert j["raw"] == [obs.WITNESSED, obs.WITNESSED, obs.UNAVAILABLE, obs.UNAVAILABLE]
    assert d["raw"] == [obs.UNAVAILABLE, obs.UNAVAILABLE, obs.WITNESSED, obs.WITNESSED]
    assert d["cumulative"] == [False] * 4
    with pytest.raises(ValueError, match="subject"):
        obs.cumulative(
            [
                ("jaw", obs.WITNESSED),
                ("jaw", obs.WITNESSED),
                ("dock", obs.WITNESSED),
                ("dock", obs.WITNESSED),
            ]
        )


def test_depth_or_general_contact_or_dial_alone_cannot_identify_target_seating():
    t = [0, 1, 2]
    a = angles([-7.5, 0, 7.5])
    for side, interface, forces, status in [
        ("SEPARATE", "seat", [1] * 3, obs.NO_WITNESS),
        ("COMPATIBLE", "general", [1] * 3, obs.UNAVAILABLE),
        ("COMPATIBLE", "seat", [0] * 3, obs.NO_WITNESS),
        ("AMBIGUOUS", "seat", [1] * 3, obs.UNAVAILABLE),
        ("MISSING", "seat", [1] * 3, obs.UNAVAILABLE),
    ]:
        d = obs.dock_receipt(t, a, [{"status": side}] * 3, dict(interface=interface, forces=forces))
        assert d["raw"][2:] == [status, status]


def test_hidden_crossing_unknown_clocks_and_contact_gap():
    t = [0, 1, 2, 3, 4]
    a = angles([-7.5, -7.5, 7.5, -7.5, -7.5])
    s = [{"status": "COMPATIBLE"}] * 5
    f = {"interface": "seat", "forces": [1] * 5}
    assert obs.dock_receipt(t, a, s, f)["raw"][3] == obs.WITNESSED
    assert (
        obs.dock_receipt([0, 4], a[::4], s[::4], f | {"forces": [1, 1]})["raw"][3] == obs.NO_WITNESS
    )
    for bad in ([0, 1, None, 3, 4], list(reversed(t))):
        assert obs.dock_receipt(bad, a, s, f)["raw"][3] == obs.UNAVAILABLE
    assert obs.dock_receipt(t, a, s, f | {"forces": [1, 1, 0, 1, 1]})["raw"][3] == obs.NO_WITNESS
