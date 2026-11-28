"""Held-out action chunks use observations only and exclude missing future anchors."""

import numpy as np
import pytest

KEYS = (
    "observation.state",
    *(
        "observation.images." + c
        for c in ("virtual_wide_minus", "virtual_wide_plus", "virtual_top")
    ),
)


def data():
    rows = []
    for ep in range(2):
        for t in range(3):
            rows.append(
                {
                    "index": ep * 3 + t,
                    "episode_index": ep,
                    "frame_index": t,
                    "simulation.group": 96,
                    "simulation.source_episode": 192 + ep,
                    "simulation.source_frame": t,
                    "simulation.direction": -1 if ep == 0 else 1,
                    "action": [10 * ep + t] * 12,
                    "observation.state": [10 * ep + t - 1] * 12,
                }
            )
    # An exact forecast on existing anchors. Values outside the episode must never enter the score.
    pred = np.full((6, 4, 12), 10000.0, dtype=np.float32)
    for i, r in enumerate(rows):
        for h in range(3 - r["frame_index"]):
            pred[i, h] = rows[i + h]["action"]
    return rows, pred


def test_every_horizon_uses_only_existing_source_labels_and_separate_units():
    from kedalion.bringup.synthetic_act_heldout import score_predictions

    r, p = data()
    score = score_predictions(r, {"oracle": p, "changed": p + 1.0})
    assert sorted(score["source_episodes"]) == [192, 193] and score["original_groups"] == [96]
    original = score["conditions"]["oracle"]["all"]
    assert [h["frames"] for h in original] == [6, 4, 2, 0]
    assert original[-1]["joint_mae"] is None
    assert original[0]["joint_mae"] == dict.fromkeys(score["motion_order"], 0.0)
    assert [h["frames"] for h in score["conditions"]["oracle"]["by_source_episode"]["192"]] == [
        3,
        2,
        1,
        0,
    ]
    assert original[2]["proximal_mae_deg"] == {"left": 0.0, "right": 0.0}
    assert original[0]["jaw_mae_pct"] == {"left": 0.0, "right": 0.0}
    changed = score["conditions"]["changed"]["all"][0]
    assert changed["proximal_mae_deg"] == {"left": 1.0, "right": 1.0}
    assert changed["jaw_mae_pct"] == {"left": 1.0, "right": 1.0}


def test_hold_and_train_mean_have_their_own_frozen_source():
    from kedalion.bringup.synthetic_act_heldout import baselines, score_predictions

    r, _ = data()
    b = baselines(r, [0.5] * 12, 4)
    assert np.array_equal(b["persistence"][:, 0], np.asarray([q["observation.state"] for q in r]))
    assert np.all(b["train_mean"] == 0.5)
    scores = score_predictions(r, b)
    assert [
        s["proximal_mae_deg"]["left"] for s in scores["conditions"]["persistence"]["all"][:3]
    ] == [1, 2, 3]


def test_inference_input_whitelist_and_swap_only_named_wide_role():
    from kedalion.bringup.synthetic_act_heldout import heldout_inputs

    item = {k: object() for k in (*KEYS, "index", "action", "simulation.proposed_action")}
    clean = heldout_inputs(item, swap=False)
    assert list(clean) == list(KEYS)
    assert all(clean[k] is item[k] for k in KEYS)
    s = heldout_inputs(item, swap=True)
    assert s[KEYS[1]] is item[KEYS[2]] and s[KEYS[2]] is item[KEYS[1]]
    assert s[KEYS[0]] is item[KEYS[0]] and s[KEYS[3]] is item[KEYS[3]]
    assert clean[KEYS[1]] is item[KEYS[1]]
    del item[KEYS[3]]
    with pytest.raises(ValueError, match="missing"):
        heldout_inputs(item, swap=False)


@pytest.mark.parametrize(
    "change",
    [
        "duplicate_frame",
        "split_episode",
        "crossed_group",
        "unpaired",
        "nan",
        "truncated",
        "bad_direction",
    ],
)
def test_malformed_heldout_populations_are_refused(change):
    from kedalion.bringup.synthetic_act_heldout import score_predictions

    rows, p = data()
    if change == "duplicate_frame":
        rows[1]["frame_index"] = 0
    if change == "split_episode":
        rows[1]["simulation.source_episode"] += 1
    if change == "crossed_group":
        rows[-1]["simulation.group"] += 1
    if change == "unpaired":
        rows = rows[:3]
        p = p[:3]
    if change == "nan":
        p[0, 0, 0] = np.nan
    if change == "truncated":
        p = p[:2]
    if change == "bad_direction":
        rows[-1]["simulation.direction"] = -1
    with pytest.raises(ValueError):
        score_predictions(rows, {"p": p})
