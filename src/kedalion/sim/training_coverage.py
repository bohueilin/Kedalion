"""Nested recruitment of complete twin starts for generated-data learning curves."""

from numbers import Integral

import numpy as np


def _ids(values, label):
    values = tuple(values)
    if (
        not values
        or any(isinstance(v, bool) or not isinstance(v, Integral) or v < 0 for v in values)
        or len(set(values)) != len(values)
    ):
        raise ValueError(f"expected distinct nonnegative {label}")
    return tuple(int(v) for v in values)


def nested_training_groups(pool, counts, *, heldout, seed):
    """Return sorted groups per nested size; all seeds yield the same full-data fit order."""
    original = sorted(_ids(pool, "training groups"))
    excluded = _ids(heldout, "evaluation groups")
    sizes = _ids(counts, "subset sizes")
    if set(original).intersection(excluded):
        raise ValueError("training and evaluation groups overlap")
    if list(sizes) != sorted(sizes) or sizes[0] < 1 or sizes[-1] > len(original):
        raise ValueError("subset sizes must increase within the available pool")
    order = (
        original
        if seed is None
        else np.random.Generator(np.random.PCG64(seed)).permutation(original).tolist()
    )
    return {n: tuple(sorted(order[:n])) for n in sizes}


def paired_episode_rows(selected, groups, directions):
    """Look up each original signed trajectory by identity, independent of archive row order."""
    keys = sorted(_ids(selected, "selected groups"))
    groups, directions = np.asarray(groups), np.asarray(directions)
    if groups.ndim != 1 or directions.shape != groups.shape:
        raise ValueError("expected aligned twin identity columns")
    rows = []
    for group in keys:
        members = np.flatnonzero(groups == group)
        if len(members) != 2 or set(directions[members]) != {-1, 1}:
            raise ValueError(f"expected a complete signed twin for group {group}")
        rows.extend(members[np.argsort(directions[members])])
    return np.asarray(rows, dtype=np.int64)
