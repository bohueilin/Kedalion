"""Audit an observed-history policy's two-step native queue in generated episodes."""

import numpy as np


def verify_fifo_readback(state, delta, normalized, decoded, selected, scale, eps):
    """Check each previous read, issue-time inverse and actual selection in original units."""
    fields = [state, delta, normalized, decoded, selected, scale]
    if not all(isinstance(a, np.ndarray) and a.dtype == np.float32 for a in fields):
        raise ValueError("expected float32 readback")
    if (
        any(not np.isfinite(a).all() for a in fields)
        or type(eps) not in (float, int)
        or not np.isfinite(eps)
        or eps <= 0
        or np.any(scale < 0)
    ):
        raise ValueError("expected finite readback and valid action scale")
    if state.ndim != 3 or state.shape[-1] != 12:
        raise ValueError("wrong native state inventory")
    ticks, episodes, _ = state.shape
    if (
        not ticks
        or ticks % 2
        or not episodes
        or delta.shape != (ticks, episodes, 6)
        or normalized.shape != (ticks // 2, episodes, 4, 12)
        or decoded.shape != normalized.shape
        or selected.shape != state.shape
        or scale.shape != (12,)
    ):
        raise ValueError("wrong two-step queue or checkpoint inventory")
    moving = state[:, :, [0, 1, 2, 6, 7, 8]]
    if np.any(delta[0] != 0) or not np.array_equal(delta[1:], moving[1:] - moving[:-1]):
        raise ValueError("previous realized read differs")
    if not np.array_equal(decoded, state[::2, :, None] + normalized * (scale + np.float32(eps))):
        raise ValueError("action scale or issue anchor differs")
    if not np.array_equal(selected[::2], decoded[:, :, 0]) or not np.array_equal(
        selected[1::2], decoded[:, :, 1]
    ):
        raise ValueError("selected head or issue anchor differs")
    return {
        "episode_ticks": ticks * episodes,
        "issued_scalars": decoded.size,
        "selected_scalars": selected.size,
    }
