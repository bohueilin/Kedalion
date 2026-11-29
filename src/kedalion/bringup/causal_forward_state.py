"""Independent original-row reconstruction for the generated causal-state training treatment."""

from __future__ import annotations

import hashlib

import numpy as np

from kedalion.bringup.causal_residual_features import ACTIVE, STATIC


def verify_factor_state(rows, ids, source_state, mean, std, velocity_rms, eps, history, receipt):
    """Join raw rows to original source positions before reconstructing a forward tensor hash."""
    q, ids = np.asarray(source_state), np.asarray(ids)
    stats = [np.asarray(v) for v in (mean, std, velocity_rms)]
    if (
        len(rows) != 8
        or q.ndim != 2
        or q.shape[1] != 12
        or q.dtype != np.float32
        or ids.dtype != np.int64
        or ids.shape != (len(q), 2)
        or any(
            a.shape != (n,) or a.dtype != np.float32 or not np.isfinite(a).all()
            for a, n in zip(stats, (12, 12, 6), strict=True)
        )
        or type(history) is not bool
        or type(eps) not in (float, int)
        or not 0 < eps <= np.finfo(np.float32).max
        or np.any(stats[1] < 0)
        or np.any(stats[2] < 0)
    ):
        raise ValueError("invalid original state, normalization or expected batch")
    value = []
    indices = []
    priors = []
    for row in rows:
        i, ep, t = (row[k] for k in ("index", "episode_index", "frame_index"))
        if (
            any(type(x) is not int or x < 0 for x in (i, ep, t))
            or i >= len(q)
            or tuple(ids[i]) != (ep, t)
            or not np.array_equal(q[i], row["raw_observation_state"])
        ):
            raise ValueError("sampled state or original source identity differs")
        prior = None
        diff = np.zeros(6, np.float32)
        if t:
            prior = i - 1
            if prior < 0 or tuple(ids[prior]) != (ep, t - 1):
                raise ValueError("previous position crosses an original episode boundary")
            diff = q[i, list(ACTIVE)] - q[prior, list(ACTIVE)]
        normalized = (q[i] - stats[0]) / (stats[1] + np.float32(eps))
        if np.any(normalized[list(STATIC)] != 0):
            raise ValueError("original reserved coordinates have nonzero normalized values")
        if history:
            normalized[list(STATIC)] = diff / (stats[2] + np.float32(eps))
        value.append(normalized)
        indices.append(i)
        priors.append(prior)
    out = np.asarray(value, np.float32)
    digest = hashlib.sha256(out.tobytes()).hexdigest()
    if not np.isfinite(out).all() or receipt != {
        "dtype": "torch.float32",
        "shape": [8, 12],
        "sha256": digest,
    }:
        raise ValueError("actual normalized state tensor disagrees with its source history")
    return {"source_indices": indices, "prior_indices": priors, "state_sha256": digest}
