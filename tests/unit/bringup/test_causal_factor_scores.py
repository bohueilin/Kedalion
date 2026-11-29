"""Factorial error effects are paired within each original twin-start and training seed."""

import numpy as np
import pytest


def data():
    gs = [832, 833]
    seeds = [1904, 1905]
    ids = np.asarray([[2 * g + j, t] for g in gs for j in (0, 1) for t in range(6)], np.int64)
    y = np.tile(np.arange(6), 4).astype(np.float32)[:, None] + np.zeros((len(ids), 12), np.float32)
    z = y[:, None, :] + np.arange(4, dtype=np.float32)[None, :, None]
    p = {
        f"{c}-s{s}": z + d
        for s in seeds
        for c, d in (("base", 9), ("history", 5), ("scale", 7), ("both", 1))
    }
    for m in ("persistence", "velocity", "linear_history"):
        p[m] = z + 2
    return gs, seeds, ids, y, p


def test_four_conditional_effects_and_interaction_keep_their_direction_and_groups():
    from kedalion.bringup.causal_factor_scores import score_factors

    gs, seeds, ids, y, p = data()
    p["both-s1904"][:, :, 5] += 20
    r = score_factors(gs, seeds, ids, y, p)
    assert [x["frames"] for x in r["methods"]["both-s1904"]] == [24, 20, 16, 12]
    at = r["methods"]["both-s1904"][0]
    assert at["joint_mae"]["left_gripper.pos"] == 21
    assert (
        at["proximal_mae_deg"] == {"left": 1, "right": 1}
        and at["opening_frames"] == 4
        and at["interior_frames"] == 20
    )
    e = r["effects"]["1904"]
    expected = {
        "history_at_original_scale": -4,
        "history_at_rms": -6,
        "scale_without_history": -2,
        "scale_with_history": -4,
        "history_main": -5,
        "scale_main": -3,
        "interaction": -2,
        "both_minus_persistence": -1,
    }
    for k, v in expected.items():
        a = e[k][0]["left"]
        assert (
            a["mean_deg"] == v
            and a["groups"] == [v, v]
            and (a["wins"], a["ties"], a["losses"]) == (2, 0, 0)
        )
    assert list(r["by_group"]) == ["832", "833"] and set(r["effects"]) == {"1904", "1905"}


@pytest.mark.parametrize(
    "fault",
    [
        "missing_cell",
        "wrong_seed",
        "nonfinite",
        "swapped",
        "missing_anchor",
        "incomplete_horizon",
        "bad_groups",
    ],
)
def test_refuses_incomplete_paired_forecasts(fault):
    from kedalion.bringup.causal_factor_scores import score_factors

    gs, seeds, ids, y, p = data()
    if fault == "missing_cell":
        p.pop("both-s1904")
    if fault == "wrong_seed":
        seeds[1] = 1906
    if fault == "nonfinite":
        p["velocity"][0, 0, 0] = np.nan
    if fault == "swapped":
        ids[0, 0] = 1665
    if fault == "missing_anchor":
        ids = ids[:-1]
    if fault == "incomplete_horizon":
        p["history-s1904"] = p["history-s1904"][:, :3]
    if fault == "bad_groups":
        gs.reverse()
    with pytest.raises(ValueError):
        score_factors(gs, seeds, ids, y, p)
