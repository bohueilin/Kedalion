"""Anchor-relative targets for an offline synthetic native RGB action-head comparison."""

import numpy as np


def _inputs(anchor, chunk, std, eps):
    q, y, s = map(np.asarray, (anchor, chunk, std))
    if (
        q.ndim != 2
        or not len(q)
        or q.shape[1] != 12
        or y.ndim != 3
        or y.shape[0] != len(q)
        or not y.shape[1]
        or y.shape[2] != 12
        or s.shape != (12,)
        or any(x.dtype != np.float32 or not np.isfinite(x).all() for x in (q, y, s))
        or np.any(s < 0)
        or type(eps) not in (int, float)
        or not 0 < eps <= np.finfo(np.float32).max
    ):
        raise ValueError("expected a finite float32 anchor, native action chunk and action scale")
    with np.errstate(over="ignore"):
        denom = s + np.float32(eps)
    if not np.isfinite(denom).all() or np.any(denom <= 0):
        raise ValueError("invalid native action denominator")
    return q[:, None, :], y, denom


def encode_residual(anchor, absolute, std, eps):
    """Subtract the observed anchor from every action horizon, then use native action units."""
    q, y, denom = _inputs(anchor, absolute, std, eps)
    with np.errstate(over="ignore", invalid="ignore"):
        residual = (y - q) / denom
    if not np.isfinite(residual).all():
        raise ValueError("action residual is outside the float32 representation")
    return residual


def decode_residual(anchor, normalized, std, eps):
    """Recover an absolute action at each horizon from the same issue-time anchor."""
    q, z, denom = _inputs(anchor, normalized, std, eps)
    with np.errstate(over="ignore", invalid="ignore"):
        absolute = q + z * denom
    if not np.isfinite(absolute).all():
        raise ValueError("decoded absolute action is outside the float32 representation")
    return absolute
