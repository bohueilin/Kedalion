"""Score matched compact/broad native RGB ACT forecasts on entire original start groups."""

from __future__ import annotations

import numpy as np

from kedalion.bringup.synthetic_act_heldout import ORDER, score_predictions
from kedalion.bringup.synthetic_expanded_heldout import _aggregate


def _paired(by_group, left, right):
    horizons = []
    for h in range(4):
        pairs = {}
        for arm in ("left", "right"):
            delta = [
                row["methods"][left][h]["proximal_mae_deg"][arm]
                - row["methods"][right][h]["proximal_mae_deg"][arm]
                for row in by_group.values()
            ]
            pairs[arm] = {
                "mean_delta_deg": sum(delta) / len(delta),
                "wins": sum(d < 0 for d in delta),
                "ties": sum(d == 0 for d in delta),
                "losses": sum(d > 0 for d in delta),
            }
        horizons.append(pairs)
    return horizons


def compare_coverage(groups, seeds, ids, states, targets, predictions):
    """Keep model seeds distinct and truncate each forecast at its source episode boundary."""
    if (
        not groups
        or groups != sorted(set(groups))
        or any(type(g) is not int or g < 0 for g in groups)
        or not seeds
        or len(seeds) != len(set(seeds))
        or any(type(s) is not int for s in seeds)
    ):
        raise ValueError("invalid confirmation groups or paired training seeds")
    names = [f"{r}-s{s}" for s in seeds for r in ("compact", "broad")]
    n = len(ids)
    per_episode, rem = divmod(n, 2 * len(groups))
    if (
        rem
        or per_episode < 4
        or np.shape(ids) != (n, 2)
        or not np.issubdtype(np.asarray(ids).dtype, np.integer)
        or np.shape(states) != (n, 12)
        or np.shape(targets) != (n, 12)
        or not np.isfinite(states).all()
        or not np.isfinite(targets).all()
        or set(predictions) != set(names)
        or any(np.shape(p) != (n, 4, 12) for p in predictions.values())
    ):
        raise ValueError("incomplete source, role, training seed or forecast")
    rows = []
    for i, (original, frame) in enumerate(ids):
        e, t = divmod(i, per_episode)
        group = groups[e // 2]
        ep = 2 * group + e % 2
        if original != ep or frame != t:
            raise ValueError("original signed episode or source-frame identity differs")
        rows.append(
            {
                "index": i,
                "episode_index": e,
                "frame_index": t,
                "simulation.source_episode": ep,
                "simulation.source_frame": t,
                "simulation.group": group,
                "simulation.direction": (-1, 1)[e % 2],
                "observation.state": states[i],
                "action": targets[i],
            }
        )
    persistence = np.broadcast_to(np.asarray(states)[:, None, :], (n, 4, 12))
    scores = score_predictions(rows, predictions | {"persistence": persistence})["conditions"]
    by_group = {}
    for g in groups:
        episodes = [2 * g, 2 * g + 1]
        by_group[str(g)] = {
            "source_episodes": episodes,
            "methods": {
                name: [
                    _aggregate([values["by_source_episode"][str(e)][h] for e in episodes])
                    for h in range(4)
                ]
                for name, values in scores.items()
            },
        }
    paired = {}
    for seed in seeds:
        compact, broad = f"compact-s{seed}", f"broad-s{seed}"
        paired[str(seed)] = {
            "broad_minus_compact": _paired(by_group, broad, compact),
            "compact_minus_persistence": _paired(by_group, compact, "persistence"),
            "broad_minus_persistence": _paired(by_group, broad, "persistence"),
        }
    return {
        "schema_id": "kedalion.broader-rgb-comparison.v1",
        "scope": "SIMULATION_ONLY",
        "groups": groups,
        "seeds": seeds,
        "motion_order": ORDER,
        "methods": {name: v["all"] for name, v in scores.items()},
        "by_group": by_group,
        "paired_by_seed": paired,
    }
