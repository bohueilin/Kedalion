"""Frozen RGB checkpoint action errors by original held-out group."""

import numpy as np
import pytest

METHODS = ("native", "native_swap", "corrected", "corrected_swap")


def cohort():
    rows = []
    for group in range(96, 99):
        for twin in range(2):
            ep = 2 * group + twin
            for t in range(4):
                i = len(rows)
                state = np.full(12, group * 0.25 + t / 8)
                target = state.copy()
                target[:3] += 2
                target[6:9] += 1
                target[5] += 5
                rows.append(
                    {
                        "index": i,
                        "frame_index": t,
                        "episode_index": 2 * (group - 96) + twin,
                        "simulation.source_frame": t,
                        "simulation.source_episode": ep,
                        "simulation.group": group,
                        "simulation.direction": (-1, 1)[twin],
                        "action": target.tolist(),
                        "observation.state": state.tolist(),
                    }
                )
    p = np.zeros((len(rows), 4, 12), np.float32)
    for i, r in enumerate(rows):
        for h in range(4):
            p[i, h] = rows[min(i + h, i + 3 - r["frame_index"])]["action"]
            p[i, h, :3] += r["simulation.group"] - 96
            p[i, h, 6:9] += 2 * (r["simulation.group"] - 96)
    return rows, {k: p.copy() for k in METHODS}


def test_group_population_separation_horizon_denominators_and_paired_outcomes():
    from kedalion.bringup.synthetic_expanded_heldout import group_scores

    rows, p = cohort()
    s = group_scores(rows, p, [96, 97, 98], [96], 4)
    assert s["populations"]["all"]["groups"] == [96, 97, 98]
    assert s["populations"]["new"]["groups"] == [97, 98]
    assert s["populations"]["replay"]["groups"] == [96]
    assert [h["frames"] for h in s["groups"]["97"]["methods"]["native"]] == [8, 6, 4, 2]
    assert [h["frames"] for h in s["populations"]["new"]["methods"]["native"]] == [16, 12, 8, 4]
    h = s["groups"]["97"]["methods"]["native"][0]
    assert h["proximal_mae_deg"] == {"left": 1, "right": 2}
    assert h["joint_mae"]["left_gripper.pos"] == 0
    assert s["groups"]["97"]["methods"]["persistence"][0]["joint_mae"]["left_gripper.pos"] == 5
    assert s["populations"]["all"]["versus_persistence"]["native"][0]["left"] == {
        "wins": 2,
        "ties": 1,
        "losses": 0,
    }
    assert s["populations"]["new"]["versus_persistence"]["native"][0]["right"] == {
        "wins": 0,
        "ties": 0,
        "losses": 2,
    }


@pytest.mark.parametrize(
    "change",
    [
        "missing_group",
        "mislabelled",
        "half_twin",
        "extra_checkpoint",
        "wrong_horizon",
        "replay",
        "timeline",
    ],
)
def test_missing_original_group_twin_anchor_or_checkpoint_refuses(change):
    from kedalion.bringup.synthetic_expanded_heldout import group_scores

    rows, p = cohort()
    gs = [96, 97, 98]
    prior = [96]
    if change == "missing_group":
        gs = gs[:-1]
    if change == "mislabelled":
        rows[0]["simulation.group"] = 97
    if change == "half_twin":
        rows = rows[:-4]
        p = {k: v[:-4] for k, v in p.items()}
    if change == "extra_checkpoint":
        p["untrained"] = p["native"]
    if change == "wrong_horizon":
        p["native"] = p["native"][:, :3]
    if change == "replay":
        prior = [99]
    if change == "timeline":
        rows[-1]["simulation.source_frame"] = 31
    with pytest.raises(ValueError):
        group_scores(rows, p, gs, prior, 4)
