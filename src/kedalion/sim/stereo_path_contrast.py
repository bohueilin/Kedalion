"""Compare two causal decoders on each other's retained synthetic control paths."""

import numpy as np


def _ordered(cell):
    groups, directions, ticks = (np.asarray(cell[k]) for k in ("group", "direction", "ticks"))
    if (
        groups.ndim != 1
        or not groups.size
        or groups.dtype.kind not in "iu"
        or directions.shape != groups.shape
        or directions.dtype.kind not in "if"
        or not np.isin(directions, [-1, 1]).all()
        or ticks.ndim != 1
        or not ticks.size
        or ticks.dtype.kind not in "iu"
        or not np.array_equal(ticks, np.arange(len(ticks)))
    ):
        raise ValueError("expected identified opposite-direction twins and contiguous query ticks")
    order = np.lexsort((directions, groups))
    ids = groups[order]
    if (
        len(ids) % 2
        or not np.array_equal(ids[::2], ids[1::2])
        or len(np.unique(ids)) != len(ids) // 2
        or not np.array_equal(directions[order], np.tile([-1, 1], len(ids) // 2))
    ):
        raise ValueError("each group must have exactly one episode of each direction")
    valid = np.asarray(cell["valid"])
    value = np.asarray(cell["value"], dtype=float)
    if (
        valid.shape != (len(ids), len(ticks))
        or valid.dtype != bool
        or value.shape != valid.shape
        or not np.isfinite(value[valid]).all()
    ):
        raise ValueError("each available identified query needs one finite measurement")
    return ids, ticks, valid[order], value[order]


def _effects(values, mask):
    if not mask.any():
        return {"cell_means": None, "delta": None}
    selected = {k: v[mask] for k, v in values.items()}
    contrasts = {
        label: float((selected[end] - selected[start]).mean())
        for label, end, start in (
            ("total_D_minus_A", "D", "A"),
            ("B_minus_A", "B", "A"),
            ("D_minus_B", "D", "B"),
            ("C_minus_A", "C", "A"),
            ("D_minus_C", "D", "C"),
        )
    }
    return {
        "cell_means": {k: float(v.mean()) for k, v in selected.items()},
        "delta": contrasts,
    }


def matched_path_contrast(cells: dict) -> dict:
    """Restrict four cells to shared twin IDs, query ticks and observation availability.

    A and B use the first path; C and D use the second. A and C use the first
    decoder; B and D use the second. Each decomposition holds one factor fixed at a time.
    """
    if set(cells) != set("ABCD"):
        raise ValueError("expected the four path-by-decoder cells A, B, C and D")
    ids, ticks, _, _ = _ordered(cells["A"])
    values, flags = {}, {}
    for k in "ABCD":
        other_ids, other_ticks, flags[k], values[k] = _ordered(cells[k])
        if not np.array_equal(ids, other_ids) or not np.array_equal(ticks, other_ticks):
            raise ValueError("cells cover different episode groups or ticks")
    common = np.logical_and.reduce(list(flags.values()))
    groups = []
    for group in ids[::2]:
        within = ids == group
        paired = common[within]
        groups.append(
            {
                "group": int(group),
                "attempted": int(paired.size),
                "common": int(paired.sum()),
                **_effects({k: v[within] for k, v in values.items()}, paired),
            }
        )
    return {
        "attempted": int(common.size),
        "available": {k: int(v.sum()) for k, v in flags.items()},
        "common": int(common.sum()),
        **_effects(values, common),
        "by_group": groups,
    }
