"""Causal original-unit controls for the generated six-coordinate trajectory study."""

import numpy as np


def forecast_rows(positions, horizon, *, include_history):
    """Build legal features and labels without joining the end of one episode to another."""
    q = np.asarray(positions)
    if (
        q.ndim != 3
        or q.dtype != np.float32
        or not len(q)
        or q.shape[-1] != 6
        or not np.isfinite(q).all()
        or type(horizon) is not int
        or not 0 <= horizon < q.shape[1] - 1
    ):
        raise ValueError("expected finite original float32 episodes and a legal horizon")
    q = q.astype(np.float64)
    distance = horizon + 1
    anchor, target = q[:, :-distance], q[:, distance:]
    parts = [np.ones((*anchor.shape[:2], 1)), anchor]
    if include_history:
        history = np.zeros_like(anchor)
        history[:, 1:] = np.diff(anchor, axis=1)
        parts.append(history)
    return np.concatenate(parts, axis=2), target, anchor


def fit_motion(positions, horizon, *, include_history):
    """Fit the absolute and issue-anchor-residual variants with the same training rows."""
    x, y, q = forecast_rows(positions, horizon, include_history=include_history)
    x = x.reshape(-1, x.shape[-1])
    responses = np.concatenate([y, y - q, q], axis=2).reshape(-1, 18)
    coefs, _, rank, singular = np.linalg.lstsq(x, responses, rcond=None)
    return {
        "horizon": horizon,
        "include_history": include_history,
        "absolute": coefs[:, :6],
        "residual": coefs[:, 6:12],
        "anchor_projection": coefs[:, 12:],
        "singular_values": singular,
        "rank": int(rank),
        "training_rows": len(x),
    }


def predict_motion(fit, positions, horizon, *, include_history):
    if fit["horizon"] != horizon or fit["include_history"] != include_history:
        raise ValueError("training and evaluation features or horizons differ")
    x, _, q = forecast_rows(positions, horizon, include_history=include_history)
    velocity = np.zeros_like(q)
    velocity[:, 1:] = np.diff(q, axis=1)
    return {
        "absolute": x @ fit["absolute"],
        "residual": q + x @ fit["residual"],
        "projection_gap": q - x @ fit["anchor_projection"],
        "persistence": q,
        "velocity": q + (horizon + 1) * velocity,
    }


def twin_opening_floor(positions, horizon):
    """Minimum coordinate MAE shared predictions can achieve on opposite opening labels."""
    _, y, q = forecast_rows(positions, horizon, include_history=False)
    if len(q) % 2 or not np.array_equal(q[::2, 0], q[1::2, 0]):
        raise ValueError("opposite directions must share the same opening posture")
    return np.abs(y[::2, 0] - y[1::2, 0]) / 2
