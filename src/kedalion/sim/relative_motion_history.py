"""Past-only world-site displacements for a synthetic bimanual imitation comparison."""

import numpy as np


def site_step(current, previous):
    """Return one donor XYZ and one receiver XYZ displacement, in that order."""
    current = np.asarray(current, dtype=float)
    if (
        current.ndim != 3
        or current.shape[1:] != (2, 3)
        or not len(current)
        or not np.isfinite(current).all()
    ):
        raise ValueError("expected a finite pair of observed world points per episode")
    if previous is None:
        return np.zeros((len(current), 6))
    previous = np.asarray(previous, dtype=float)
    if previous.shape != current.shape or not np.isfinite(previous).all():
        raise ValueError("previous observations must pair the same episode rows")
    return (current - previous).reshape(len(current), 6)


def shuffled_sources(group, direction, seed):
    """Derange whole independent groups within one supplied split, preserving twin direction."""
    group = np.asarray(group)
    direction = np.asarray(direction)
    if (
        group.ndim != 1
        or group.dtype.kind not in "iu"
        or direction.shape != group.shape
        or not np.isin(direction, (-1, 1)).all()
    ):
        raise ValueError("expected group IDs and signed twin directions for one population")
    groups = np.unique(group)
    ids = {(g, d): i for i, (g, d) in enumerate(zip(group, direction, strict=True))}
    if (
        len(groups) < 2
        or len(group) != 2 * len(groups)
        or any((g, sign) not in ids for g in groups for sign in (-1, 1))
    ):
        raise ValueError("a derangement requires two or more complete twin groups")
    perm = groups.copy()
    rng = np.random.default_rng(seed)
    for i in range(len(groups) - 1, 0, -1):
        j = int(rng.integers(i))
        perm[i], perm[j] = perm[j], perm[i]
    donor_group = dict(zip(groups, perm, strict=True))
    return np.array([ids[donor_group[g], d] for g, d in zip(group, direction, strict=True)])


def history_features(base, delta, mode, sources):
    """Fill the original six unused coordinates; preserve the contemporaneous state and error."""
    base = np.asarray(base)
    delta = np.asarray(delta)
    if (
        base.ndim != 2
        or base.shape[1] != 12
        or not len(base)
        or delta.shape != (len(base), 6)
        or not np.isfinite(base).all()
        or not np.isfinite(delta).all()
        or np.any(base[:, 6:] != 0)
    ):
        raise ValueError("expected finite structured rows with six available coordinates")
    out = base.astype(np.result_type(base, delta), copy=True)
    if mode == "shuffled":
        sources = np.asarray(sources)
        ids = np.arange(len(base))
        if (
            sources.shape != ids.shape
            or sources.dtype.kind not in "iu"
            or not np.array_equal(np.sort(sources), ids)
            or (sources == ids).any()
        ):
            raise ValueError("cross-wired features require a complete deranged source map")
        out[:, 6:] = delta[sources]
    elif mode == "genuine":
        out[:, 6:] = delta
    elif mode != "zero":
        raise ValueError("unknown motion-history treatment")
    return out
