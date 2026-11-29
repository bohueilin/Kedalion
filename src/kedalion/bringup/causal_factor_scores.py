"""Score paired original-unit errors and the interaction of history and residual scale."""

from __future__ import annotations

import numpy as np

from kedalion.bringup.synthetic_act_heldout import ORDER

CELLS = ("base", "history", "scale", "both")
REFERENCES = ("persistence", "velocity", "linear_history")


def _proximal(v):
    return {"left": float(v[:3].mean()), "right": float(v[6:9].mean())}


def _metrics(err):
    avg = err.mean(axis=(0, 1, 2))
    op = err[:, :, 0].mean(axis=(0, 1))
    mid = err[:, :, 1:].mean(axis=(0, 1, 2)) if err.shape[2] > 1 else None
    opens = err.shape[0] * err.shape[1]
    return {
        "frames": opens * err.shape[2],
        "joint_mae": dict(zip(ORDER, avg.tolist(), strict=True)),
        "proximal_mae_deg": _proximal(avg),
        "opening_frames": opens,
        "opening_proximal_mae_deg": _proximal(op),
        "interior_frames": opens * (err.shape[2] - 1),
        "interior_proximal_mae_deg": None if mid is None else _proximal(mid),
    }


def _contrasts(values, seed):
    base, history, scale, both = (values[f"{c}-s{seed}"] for c in CELLS)
    h0, h1 = history - base, both - scale
    s0, s1 = scale - base, both - history
    effects = {
        "history_at_original_scale": h0,
        "history_at_rms": h1,
        "scale_without_history": s0,
        "scale_with_history": s1,
        "history_main": (h0 + h1) / 2,
        "scale_main": (s0 + s1) / 2,
        "interaction": h1 - h0,
    }
    for c in CELLS:
        effects[c + "_minus_persistence"] = values[f"{c}-s{seed}"] - values["persistence"]
    return effects


def score_factors(groups, seeds, ids, targets, predictions):
    """Use all four horizons within each original episode; keep seeds and start groups explicit."""
    if (
        not groups
        or groups != sorted(set(groups))
        or any(type(x) is not int or x < 0 for x in groups)
        or not seeds
        or len(seeds) != len(set(seeds))
        or any(type(s) is not int for s in seeds)
    ):
        raise ValueError("invalid original evaluation groups or training seeds")
    names = {f"{c}-s{s}" for c in CELLS for s in seeds} | set(REFERENCES)
    n = len(ids)
    eg = 2 * len(groups)
    length, rem = divmod(n, eg)
    if (
        rem
        or length < 4
        or np.shape(targets) != (n, 12)
        or not np.isfinite(targets).all()
        or np.asarray(ids).dtype != np.int64
        or set(predictions) != names
    ):
        raise ValueError("incomplete original source groups or paired treatment cells")
    original = np.asarray(
        [[2 * g + direction, t] for g in groups for direction in (0, 1) for t in range(length)],
        np.int64,
    )
    if not np.array_equal(ids, original):
        raise ValueError("crossed or missing original signed episode/frame")
    y = np.asarray(targets, np.float64).reshape(len(groups), 2, length, 12)
    methods = {}
    per = {str(g): {} for g in groups}
    group_values = {}
    effects = {str(s): {} for s in seeds}
    for name in sorted(names):
        v = np.asarray(predictions[name], np.float64)
        if v.shape != (n, 4, 12) or not np.isfinite(v).all():
            raise ValueError("invalid native forecast shape or value")
        v = v.reshape(len(groups), 2, length, 4, 12)
        pop = []
        gmetrics = [[] for _ in groups]
        horizon = []
        for h in range(4):
            err = np.abs(v[:, :, : length - h, h] - y[:, :, h:])
            pop.append(_metrics(err))
            for i, group in enumerate(gmetrics):
                group.append(_metrics(err[i : i + 1]))
            joints = err.mean(axis=(1, 2))
            horizon.append(
                np.stack((joints[:, :3].mean(axis=1), joints[:, 6:9].mean(axis=1)), axis=1)
            )
        methods[name] = pop
        group_values[name] = np.stack(horizon)
        for g, v0 in zip(groups, gmetrics, strict=True):
            per[str(g)][name] = v0
    for s in seeds:
        for k, delta in _contrasts(group_values, s).items():
            summary = []
            for h in range(4):
                sides = {}
                for i, arm in enumerate(("left", "right")):
                    values = delta[h, :, i]
                    sides[arm] = {
                        "groups": values.tolist(),
                        "mean_deg": float(values.mean()),
                        "wins": int(np.sum(values < 0)),
                        "ties": int(np.sum(values == 0)),
                        "losses": int(np.sum(values > 0)),
                    }
                summary.append(sides)
            effects[str(s)][k] = summary
    return {
        "scope": "SIMULATION_ONLY",
        "groups": groups,
        "seeds": seeds,
        "motion_order": ORDER,
        "methods": methods,
        "by_group": per,
        "effects": effects,
    }
