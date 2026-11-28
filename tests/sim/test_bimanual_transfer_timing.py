"""Control event timing and world-frame geometry for a synthetic pair of arms."""

import mujoco
import numpy as np
import pytest

from kedalion.sim.model import bimanual_model


def trial(donor="left", cadence=3, opening=8, response=(1.0, 0.5)):
    from kedalion.sim.bimanual_transfer_timing import simulate_exchange

    return simulate_exchange(
        np.zeros((2, 5)),
        np.ones((2, 5)),
        donor=donor,
        response=response,
        cadence=cadence,
        donor_open_tick=opening,
        receiver_close_tick=6,
        ticks=14,
        grid_rad=0.2,
    )


@pytest.mark.parametrize("donor", ["left", "right"])
@pytest.mark.parametrize("cadence,opening,expected", [(1, 8, 2), (3, 8, 3), (1, 5, -1), (3, 5, 0)])
def test_detects_both_actual_movements_including_simultaneous_on_a_refill(
    donor, cadence, opening, expected
):
    result = trial(donor, cadence, opening)
    assert result["onset_gap_ticks"] == expected
    assert result["receiver_close_tick"] == 6
    assert result["donor_open_tick"] == 6 + expected
    d = int(donor == "right")
    r = 1 - d
    open_row = result["rows"][result["donor_open_tick"]]
    close_row = result["rows"][result["receiver_close_tick"]]
    assert open_row["after"][d, 5] > open_row["before"][d, 5]
    assert close_row["after"][r, 5] < close_row["before"][r, 5]
    assert open_row["issue_tick"] == result["donor_open_issue_tick"]
    assert close_row["issue_tick"] == result["receiver_close_issue_tick"]
    assert all(x["after"][d, 5] == 0 for x in result["rows"][: result["donor_open_tick"]])


def test_paired_response_uses_own_quantized_issue_state_and_no_hidden_reads():
    result = trial()
    rows = result["rows"]
    np.testing.assert_array_equal(rows[0]["command"][:, 0], [0.5, 0.5])
    np.testing.assert_array_equal(rows[0]["after"][:, 0], [0.5, 0.25])
    np.testing.assert_array_equal(rows[1]["before"], rows[0]["after"])
    np.testing.assert_array_equal(rows[1]["observation"][:, 0], [0.4, 0.2])
    np.testing.assert_array_equal(rows[2]["command"], rows[0]["command"])
    np.testing.assert_allclose(
        rows[3]["command"][:, 0],
        rows[3]["observation"][:, 0] + 0.5 * (1 - rows[3]["observation"][:, 0]),
    )
    np.testing.assert_array_equal(
        rows[0]["after"],
        trial(response=(1, 1))["rows"][0]["after"] * np.array([[1], [0.5]])
        + np.array([[0] * 6, [0] * 5 + [np.pi / 8]]),
    )


def test_right_lag_and_role_swap_use_world_frame_with_named_tip_centres(so101_xml):
    from kedalion.sim.bimanual_transfer_timing import world_points

    model = bimanual_model(so101_xml, (0, -0.4, 0))
    x = trial()["rows"][0]["after"]
    pts = world_points(model, x)
    data = mujoco.MjData(model)
    data.qpos[:] = x.reshape(-1)
    mujoco.mj_forward(model, data)
    for arm in ["left", "right"]:
        np.testing.assert_array_equal(
            pts[arm]["gripperframe"], data.site(f"{arm}_gripperframe").xpos
        )
        for name in ["moving_jaw_sph_tip2", "fixed_jaw_sph_tip2"]:
            np.testing.assert_array_equal(pts[arm][name], data.geom(f"{arm}_{name}").xpos)
    from kedalion.sim.bimanual_transfer_timing import event_geometry

    for giver in ("left", "right"):
        exchange = trial(giver)
        event = event_geometry(model, exchange)
        other = "right" if giver == "left" else "left"
        for when, qkey in [("pre", "before"), ("post", "after")]:
            actual = world_points(model, exchange["rows"][exchange["donor_open_tick"]][qkey])
            v = np.subtract(
                actual[giver]["moving_jaw_sph_tip2"], actual[other]["moving_jaw_sph_tip2"]
            )
            np.testing.assert_array_equal(event[when]["donor_minus_receiver_moving_tip_m"], v)
            assert event[when]["moving_tip_distance_m"] == pytest.approx(np.linalg.norm(v))
            np.testing.assert_array_equal(
                event[when]["left_minus_right_gripperframe_m"],
                np.subtract(actual["left"]["gripperframe"], actual["right"]["gripperframe"]),
            )


def test_missing_or_swapped_release_event_is_refused(so101_xml):
    from kedalion.sim.bimanual_transfer_timing import event_geometry

    model = bimanual_model(so101_xml, (0, -0.4, 0))
    exchange = trial()
    for altered in [
        exchange | {"donor_open_tick": exchange["donor_open_tick"] + 1},
        exchange | {"donor": "right"},
    ]:
        with pytest.raises(ValueError, match="movement"):
            event_geometry(model, altered)
