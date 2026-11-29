"""Paired codec-prefix comparisons and a frozen linear direction probe on simulated pixels."""

import numpy as np


def compare_prefix(raw_a, raw_b, decoded_a, decoded_b):
    arrays = [np.asarray(x) for x in (raw_a, raw_b, decoded_a, decoded_b)]
    a, b, da, db = arrays
    if (
        a.ndim != 5
        or any(x < 1 for x in a.shape)
        or a.shape[1] != 3
        or a.shape[-1] != 3
        or any(x.dtype != np.uint8 or x.shape != a.shape for x in arrays)
        or not np.array_equal(a, b)
    ):
        raise ValueError("expected identical raw RGB prefixes and matched decoded frames")
    delta = np.abs(da.astype(np.int16) - db)
    return {
        "changed_channel_count": (delta != 0).sum(axis=(2, 3, 4)).tolist(),
        "mean_abs_channel_change": delta.mean(axis=(2, 3, 4)).tolist(),
        "max_abs_channel_change": delta.max(axis=(2, 3, 4)).tolist(),
    }


def cell_features(images):
    """Exact mean per color channel in each 8 by 8 pixel cell of each modeled view."""
    a = np.asarray(images)
    if a.ndim != 5 or a.shape[1:] != (3, 48, 64, 3) or not np.isfinite(a).all():
        raise ValueError("expected three aligned 64 by 48 RGB views per row")
    cells = a.reshape(len(a), 3, 6, 8, 8, 8, 3)
    return cells.mean(axis=(3, 5), dtype=np.float64).reshape(len(a), -1)


def fit_probe(features):
    """Train a unit-penalty ridge on complete sign twins with an unpenalized intercept."""
    x = np.asarray(features, dtype=np.float64)
    if x.ndim != 2 or not len(x) or len(x) % 2 or not x.shape[1] or not np.isfinite(x).all():
        raise ValueError("expected complete, finite original training twin features")
    y = np.tile([-1.0, 1.0], len(x) // 2)
    with np.errstate(over="ignore", invalid="ignore", under="ignore"):
        mean, scale = x.mean(axis=0), x.std(axis=0)
    if not np.isfinite(mean).all() or not np.isfinite(scale).all():
        raise ValueError("feature standardization exceeds float64 range")
    scale[scale == 0] = 1
    if np.array_equal(x[::2], x[1::2]):
        # Opposite labels cancel at every identical design row. Ridge has a unique optimum.
        weight = np.zeros(x.shape[1])
    else:
        z = (x - mean) / scale
        gram = np.einsum("ik,jk->ij", z, z, optimize=False)
        dual = np.linalg.solve(gram + np.eye(len(z)), y - y.mean())
        weight = np.einsum("ij,i->j", z, dual, optimize=False)
        if not np.isfinite(weight).all():
            raise ValueError("nonfinite ridge solution")
    return {"mean": mean, "scale": scale, "weight": weight, "intercept": float(y.mean())}


def predict_probe(features, fitted):
    x = np.asarray(features, dtype=float)
    mean, scale, weight = (np.asarray(fitted[k], dtype=float) for k in ("mean", "scale", "weight"))
    intercept = np.asarray(fitted["intercept"], dtype=float)
    if x.ndim != 2 or x.shape[1:] != mean.shape or not np.isfinite(x).all():
        raise ValueError("unexpected probe features")
    if (
        scale.shape != mean.shape
        or weight.shape != mean.shape
        or intercept.ndim != 0
        or not all(np.isfinite(v).all() for v in (mean, scale, weight, intercept))
        or np.any(scale <= 0)
    ):
        raise ValueError("invalid fitted probe parameters")
    with np.errstate(over="ignore", invalid="ignore", under="ignore"):
        pred = np.einsum("ij,j->i", (x - mean) / scale, weight, optimize=False) + intercept
    if not np.isfinite(pred).all():
        raise ValueError("nonfinite direction score")
    return pred


def rank_summary(scores):
    """Report signed episode accuracy and the corresponding within-group ranking estimand."""
    pred = np.asarray(scores, dtype=float)
    if pred.ndim != 1 or not len(pred) or len(pred) % 2 or not np.isfinite(pred).all():
        raise ValueError("expected opposite signed forecasts from complete original groups")
    n = len(pred) // 2
    rank = np.sign(pred[1::2] - pred[::2])
    acc = (1 + rank) / 2
    observed = float(acc.mean())
    rng = np.random.default_rng(1198)
    flips = rng.choice([-1.0, 1.0], size=(5000, n))
    under_null = ((1 + flips * rank) / 2).mean(axis=1)
    rng = np.random.default_rng(1198)
    interval = np.quantile(acc[rng.integers(n, size=(5000, n))].mean(axis=1), [0.025, 0.975])
    y = np.tile([-1, 1], n)
    return {
        "group_count": n,
        "better": int((rank > 0).sum()),
        "worse": int((rank < 0).sum()),
        "tie": int((rank == 0).sum()),
        "episode_accuracy": float(((1 + y * np.sign(pred)) / 2).mean()),
        "within_pair_accuracy": observed,
        "one_sided_group_flip_p": (1 + int((under_null >= observed).sum())) / 5001,
        "paired_interval": interval.tolist(),
    }
