"""Match original signed whole-group observations across training data coverage and seeds."""

import numpy as np
import pytest


def data():
    groups, seeds = [384, 385], [1904, 1905, 1906]
    ids, states, targets = [], [], []
    for g in groups:
        for twin in range(2):
            for t in range(5):
                ids.append([2 * g + twin, t])
                states.append(np.full(12, t + 100 * twin))
                targets.append(np.full(12, t + 1 + 100 * twin))
    states, targets = np.asarray(states), np.asarray(targets)
    exact = targets[:, None, :] + np.arange(4)[None, :, None]
    preds = {
        f"{r}-s{s}": exact + (9 if r == "compact" else 0)
        for s in seeds
        for r in ("compact", "broad")
    }
    return groups, seeds, np.array(ids), states, targets, preds


def test_matches_groups_and_seeds_without_crossing_episode_ends_or_averaging_jaw_with_degrees():
    from kedalion.bringup.broader_rgb_outcomes import compare_coverage

    groups, seeds, ids, state, target, pred = data()
    pred["broad-s1904"][:, :, 5] += 2
    r = compare_coverage(groups, seeds, ids, state, target, pred)
    assert r["groups"] == [384, 385] and r["seeds"] == [1904, 1905, 1906]
    assert [x["frames"] for x in r["methods"]["persistence"]] == [20, 16, 12, 8]
    assert r["methods"]["broad-s1904"][0]["proximal_mae_deg"] == {"left": 0, "right": 0}
    assert r["methods"]["broad-s1904"][0]["jaw_mae_pct"] == {"left": 2, "right": 0}
    assert r["by_group"]["384"]["methods"]["persistence"][3]["proximal_mae_deg"]["right"] == 4
    assert r["paired_by_seed"]["1904"]["broad_minus_compact"][0]["left"] == {
        "wins": 2,
        "ties": 0,
        "losses": 0,
        "mean_delta_deg": -9.0,
    }
    assert r["paired_by_seed"]["1905"]["compact_minus_persistence"][0]["right"]["losses"] == 2
    assert r["paired_by_seed"]["1906"]["broad_minus_persistence"][0]["right"]["wins"] == 2


@pytest.mark.parametrize(
    "what",
    [
        "repeated_group",
        "seed_swap",
        "missing_model",
        "misbound_episode",
        "duplicate_frame",
        "nonfinite_target",
        "bad_shape",
        "nonfinite_forecast",
    ],
)
def test_refuses_incomplete_or_drifted_comparisons(what):
    from kedalion.bringup.broader_rgb_outcomes import compare_coverage

    groups, seeds, ids, s, y, p = data()
    if what == "repeated_group":
        groups[1] = groups[0]
    if what == "seed_swap":
        seeds[0] = 111
    if what == "missing_model":
        p.pop("broad-s1906")
    if what == "misbound_episode":
        ids[:5, 0] += 1000
    if what == "duplicate_frame":
        ids[4] = ids[3]
    if what == "nonfinite_target":
        y = y.astype(float)
        y[0, 0] = np.inf
    if what == "bad_shape":
        p["compact-s1904"] = y[:, None, :]
    if what == "nonfinite_forecast":
        p["broad-s1904"] = p["broad-s1904"].astype(float)
        p["broad-s1904"][0, 1, 4] = np.nan
    with pytest.raises(ValueError):
        compare_coverage(groups, seeds, ids, s, y, p)
