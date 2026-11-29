"""Causal observed motion and training-only scales for the generated two-arm ACT comparison."""

from __future__ import annotations

import numpy as np

ACTIVE = (0, 1, 2, 6, 7, 8)
STATIC = (3, 4, 5, 9, 10, 11)


def _rows(ids, q, groups):
    if (
        not isinstance(groups, list)
        or not groups
        or groups != sorted(set(groups))
        or any(type(g) is not int or g < 0 for g in groups)
    ):
        raise ValueError("expected explicit original groups")
    e = 2 * len(groups)
    if (
        not isinstance(q, np.ndarray)
        or q.ndim != 2
        or q.shape[1] != 12
        or q.dtype != np.float32
        or not np.isfinite(q).all()
        or len(q) % e
        or len(q) < 2 * e
    ):
        raise ValueError("invalid source pose array or incomplete signed episodes")
    length = len(q) // e
    expected = np.asarray(
        [[2 * g + sign, t] for g in groups for sign in (0, 1) for t in range(length)],
        dtype=np.int64,
    )
    if (
        not isinstance(ids, np.ndarray)
        or ids.dtype != np.int64
        or not np.array_equal(ids, expected)
    ):
        raise ValueError("missing or crossed original episode/frame identities")
    return e, length


def previous_differences(ids, q, groups):
    """Compute q_t − q_(t−1) for each moving coordinate, with zero at episode openings."""
    episodes, length = _rows(ids, q, groups)
    active = q[:, ACTIVE].reshape(episodes, length, 6)
    prev = np.zeros_like(active)
    prev[:, 1:] = active[:, 1:] - active[:, :-1]
    return prev.reshape(-1, 6)


def train_scales(ids, q, y, groups, horizons):
    """Accumulate squared float32 differences in float64 over actual training labels."""
    episodes, length = _rows(ids, q, groups)
    if (
        not isinstance(y, np.ndarray)
        or y.shape != q.shape
        or y.dtype != np.float32
        or not np.isfinite(y).all()
        or type(horizons) is not int
        or not 0 < horizons <= length
    ):
        raise ValueError("invalid original training actions or horizons")
    if not np.all(q[:, STATIC] == q[0, STATIC]) or not np.all(y[:, STATIC] == q[0, STATIC]):
        raise ValueError("reserved static coordinates vary in training states or targets")
    v = previous_differences(ids, q, groups).reshape(episodes, length, 6)[:, 1:]
    velocity = np.sqrt(np.square(v, dtype=np.float64).mean(axis=(0, 1))).astype(np.float32)
    states = q.reshape(episodes, length, 12)
    actions = y.reshape(episodes, length, 12)
    squares = np.zeros(12, np.float64)
    samples = 0
    for h in range(horizons):
        count = length - h
        delta = actions[:, h:] - states[:, :count]
        squares += np.square(delta, dtype=np.float64).sum(axis=(0, 1))
        samples += episodes * count
    rms = np.sqrt(squares / samples).astype(np.float32)
    if not np.isfinite(velocity).all() or not np.isfinite(rms).all():
        raise ValueError("nonfinite training motion scale")
    return {
        "velocity_rms": velocity.tolist(),
        "velocity_samples": episodes * (length - 1),
        "action_rms": rms.tolist(),
        "valid_residual_samples": samples,
    }


def history_state(normalized_state, previous_delta, velocity_rms, eps):
    """Retain the six current proximal coordinates and fill the static slots with causal motion."""
    x, v, s = map(np.asarray, (normalized_state, previous_delta, velocity_rms))
    if (
        x.ndim != 2
        or x.shape[1] != 12
        or not len(x)
        or v.shape != (len(x), 6)
        or s.shape != (6,)
        or any(z.dtype != np.float32 or not np.isfinite(z).all() for z in (x, v, s))
        or np.any(s < 0)
        or type(eps) not in (float, int)
        or not 0 < eps <= np.finfo(np.float32).max
    ):
        raise ValueError("invalid state, prior observed difference, velocity RMS or epsilon")
    if np.any(x[:, STATIC] != 0):
        raise ValueError("history requires constant zero normalized source slots")
    den = s + np.float32(eps)
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        normalized = v / den
    if not np.isfinite(normalized).all() or not np.isfinite(den).all() or np.any(den <= 0):
        raise ValueError("invalid normalized observed velocity")
    out = x.copy()
    out[:, STATIC] = normalized
    return out
