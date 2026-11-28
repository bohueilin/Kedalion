"""Report each original held-out group's action errors for two frozen RGB ACT checkpoints."""

from __future__ import annotations

import numpy as np

from kedalion.bringup.synthetic_act_heldout import ORDER, score_predictions

METHODS = ("native", "native_swap", "corrected", "corrected_swap")


def _need(ok, msg):
    if not ok:
        raise ValueError(msg)


def _aggregate(metric_rows):
    # Each element is one measured subgroup at one horizon, already in original units.
    frames = sum(r["frames"] for r in metric_rows)
    _need(frames > 0, "no valid original labels at requested horizon")
    values = {
        joint: sum(r["frames"] * r["joint_mae"][joint] for r in metric_rows) / frames
        for joint in ORDER
    }
    return {
        "frames": frames,
        "joint_mae": values,
        "proximal_mae_deg": {
            arm: sum(values[j] for j in ORDER[6 * k : 6 * k + 3]) / 3
            for k, arm in enumerate(("left", "right"))
        },
        "jaw_mae_pct": {arm: values[ORDER[6 * k + 5]] for k, arm in enumerate(("left", "right"))},
    }


def group_scores(rows, predictions, groups, replay, frames_per_episode):
    """Use all signed source twins, all original anchors and equal-weight per-arm proximal axes."""
    _need(
        isinstance(groups, list)
        and groups
        and all(type(g) is int and g >= 0 for g in groups)
        and groups == sorted(set(groups))
        and isinstance(replay, list)
        and replay
        and len(set(replay)) == len(replay)
        and set(replay) < set(groups),
        "invalid preregistered group population",
    )
    _need(
        type(frames_per_episode) is int
        and frames_per_episode >= 4
        and len(rows) == 2 * len(groups) * frames_per_episode
        and set(predictions) == set(METHODS)
        and all(v.shape == (len(rows), 4, 12) for v in predictions.values()),
        "missing original group, signed episode, model or action horizon",
    )
    for i, row in enumerate(rows):
        e, t = divmod(i, frames_per_episode)
        g = groups[e // 2]
        _need(
            row["simulation.group"] == g
            and row["simulation.source_episode"] == 2 * g + e % 2
            and row["simulation.source_frame"] == row["frame_index"] == t
            and row["episode_index"] == e
            and row["simulation.direction"] == (-1, 1)[e % 2],
            "original group, direction, episode or frame order differs",
        )
    state = np.asarray([r["observation.state"] for r in rows], dtype=np.float64)
    persistence = np.broadcast_to(state[:, None, :], (len(rows), 4, 12))
    full = score_predictions(rows, predictions | {"persistence": persistence})
    stats = {}
    for group in groups:
        episodes = [str(2 * group), str(2 * group + 1)]
        methods = {
            name: [
                _aggregate([metric["by_source_episode"][ep][h] for ep in episodes])
                for h in range(4)
            ]
            for name, metric in full["conditions"].items()
        }
        stats[str(group)] = {"source_episodes": [int(ep) for ep in episodes], "methods": methods}
    pop = {}
    for label, member in (
        ("all", groups),
        ("new", [g for g in groups if g not in replay]),
        ("replay", replay),
    ):
        method = {
            m: [_aggregate([stats[str(g)]["methods"][m][h] for g in member]) for h in range(4)]
            for m in (*METHODS, "persistence")
        }
        pairs = {}
        for m in METHODS:
            pairs[m] = []
            for h in range(4):
                sides = {}
                for arm in ("left", "right"):
                    diffs = [
                        stats[str(g)]["methods"][m][h]["proximal_mae_deg"][arm]
                        - stats[str(g)]["methods"]["persistence"][h]["proximal_mae_deg"][arm]
                        for g in member
                    ]
                    sides[arm] = {
                        "wins": sum(y < 0 for y in diffs),
                        "ties": sum(y == 0 for y in diffs),
                        "losses": sum(y > 0 for y in diffs),
                    }
                pairs[m].append(sides)
        pop[label] = {"groups": member, "methods": method, "versus_persistence": pairs}
    return {
        "scope": "SIMULATION_ONLY",
        "schema_id": "kedalion.synthetic-expanded-heldout-scores.v1",
        "motion_order": ORDER,
        "groups": stats,
        "populations": pop,
    }
