"""Paired accuracy of synthetic proximal-joint forecasts on complete starting-pose twins."""

from hashlib import sha256

import numpy as np


def _groups(group_ids):
    ids = np.asarray(group_ids)
    if (
        ids.ndim != 1
        or ids.dtype.kind not in "iu"
        or not len(ids)
        or ids[0] < 0
        or np.any(ids[:-1] >= ids[1:])
    ):
        raise ValueError("expected distinct, ascending original starting-pose groups")
    return ids


def proximal_error(group_ids, source_frames, forecasts, targets):
    """Return eligible twin anchors per horizon and mean absolute degrees per group/horizon.

    For this generated source, the two episode IDs of group g are 2*g and 2*g+1.
    Row i predicts the absolute joint target at that anchor and subsequent horizons.
    """
    ids = _groups(group_ids)
    pred = np.asarray(forecasts, dtype=np.float64)
    truth = np.asarray(targets, dtype=np.float64)
    frames = np.asarray(source_frames)
    if (
        pred.ndim != 3
        or pred.shape[2] != 3
        or truth.shape != (len(pred), 3)
        or frames.shape != (len(pred), 2)
        or frames.dtype.kind not in "iu"
        or not np.isfinite(pred).all()
        or not np.isfinite(truth).all()
    ):
        raise ValueError("expected finite aligned forecasts, targets and original frame IDs")
    ticks, remainder = divmod(len(pred), 2 * len(ids))
    horizons = pred.shape[1]
    episodes = (2 * ids[:, None] + np.arange(2)).ravel()
    if (
        remainder
        or not 0 < horizons <= ticks
        or not np.array_equal(frames[:, 0], np.repeat(episodes, ticks))
        or not np.array_equal(frames[:, 1], np.tile(np.arange(ticks), len(episodes)))
    ):
        raise ValueError("original forecast anchors must cover every complete ordered twin")
    pred = pred.reshape(len(ids), 2, ticks, horizons, 3)
    truth = truth.reshape(len(ids), 2, ticks, 3)
    errors = np.empty((len(ids), horizons))
    for h in range(horizons):
        delta = pred[:, :, : ticks - h, h] - truth[:, :, h:]
        errors[:, h] = np.abs(delta).mean(axis=(1, 2, 3))
    return 2 * (ticks - np.arange(horizons)), errors


def paired_degrees(group_ids, left, right):
    """Resample one paired MAE difference per original twin group, as in the replication study."""
    ids = _groups(group_ids)
    a, b = (np.asarray(x, dtype=np.float64) for x in (left, right))
    if len(ids) < 2 or a.shape != ids.shape or b.shape != ids.shape:
        raise ValueError("expected matched errors for at least two complete groups")
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("group errors must be finite")
    delta = a - b
    draws = np.random.Generator(np.random.PCG64(1198)).integers(
        0, len(ids), size=(5000, len(ids)), dtype=np.int64
    )
    return {
        "groups": ids.tolist(),
        "delta_deg": delta.tolist(),
        "mean_deg": float(delta.mean()),
        "interval_95_deg": np.quantile(delta[draws].mean(axis=1), [0.025, 0.975]).tolist(),
        "lower_tie_higher": [
            int((delta < 0).sum()),
            int((delta == 0).sum()),
            int((delta > 0).sum()),
        ],
        "draw_sha256": sha256(draws.tobytes()).hexdigest(),
    }
