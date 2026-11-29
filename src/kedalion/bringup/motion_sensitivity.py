"""Measure a fixed generated policy's response to a changed previous-motion input."""

import numpy as np


def _subset(label, true, altered, previous, mask):
    label, true, altered, previous = (v[mask] for v in (label, true, altered, previous))
    delta = altered - true
    frames = len(label)
    baseline = float(np.abs(true - label).mean()) if frames else None
    new = float(np.abs(altered - label).mean()) if frames else None
    squared = float(np.sum(previous * previous))
    return {
        "frames": frames,
        "coordinates": 3 * frames,
        "changed_coordinates": int(np.count_nonzero(delta)),
        "output_change_mae_deg": float(np.abs(delta).mean()) if frames else None,
        "true_label_mae_deg": baseline,
        "altered_label_mae_deg": new,
        "label_mae_change_deg": new - baseline if frames else None,
        "slope_along_previous": float(np.sum(delta * previous) / squared) if squared else None,
    }


def score_history_intervention(ids, actions, previous, true, altered, groups):
    """Score proximal forecasts and eligible sample sizes for every within-episode horizon."""
    if (
        not isinstance(groups, list)
        or not groups
        or any(type(g) is not int or g < 0 for g in groups)
        or groups != sorted(set(groups))
        or not isinstance(ids, np.ndarray)
        or ids.ndim != 2
        or ids.shape[1] != 2
        or ids.dtype != np.int64
    ):
        raise ValueError("expected explicitly ordered original identities")
    n = len(ids)
    length, rem = divmod(n, len(groups) * 2)
    if (
        rem
        or length < 4
        or not np.array_equal(
            ids, [[2 * g + sign, t] for g in groups for sign in (0, 1) for t in range(length)]
        )
    ):
        raise ValueError("incomplete or crossed original signed episode")
    arrays = [actions, previous, true, altered]
    if any(
        not isinstance(v, np.ndarray)
        or v.dtype != np.float32
        or v.shape != shape
        or not np.isfinite(v).all()
        for v, shape in zip(arrays, ((n, 12), (n, 6), (n, 4, 12), (n, 4, 12)), strict=True)
    ):
        raise ValueError("invalid original or transformed forecast array")
    if np.any(previous[ids[:, 1] == 0]):
        raise ValueError("original episodes must have zero opening movement")

    def score(start, end):
        rows = []
        local = np.arange(start, end)
        for h in range(4):
            i = local[ids[local, 1] < length - h]
            v = previous[i].astype(float)
            op = ids[i, 1] == 0
            moved = np.any(v != 0, axis=1)
            masks = {
                "all": np.ones(len(i), bool),
                "opening": op,
                "moving": moved,
                "stationary_after_opening": ~op & ~moved,
            }
            sides = {}
            for side, ax, vx in (
                ("left", slice(0, 3), slice(0, 3)),
                ("right", slice(6, 9), slice(3, 6)),
            ):
                y = actions[i + h, ax].astype(float)
                t = true[i, h, ax].astype(float)
                a = altered[i, h, ax].astype(float)
                pv = v[:, vx]
                strata = masks | {"arm_moving": np.any(pv != 0, axis=1)}
                sides[side] = {key: _subset(y, t, a, pv, mask) for key, mask in strata.items()}
            rows.append(sides)
        return rows

    span = 2 * length
    return {
        "population": score(0, n),
        "by_group": {str(g): score(i * span, (i + 1) * span) for i, g in enumerate(groups)},
    }
