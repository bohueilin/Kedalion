"""Read an observed simulator policy's linear-design leverage and its empirical rank curve."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class TrainingLeverage:
    basis: np.ndarray
    sorted_training: np.ndarray

    @classmethod
    def fit(cls, training_features):
        x = np.asarray(training_features, dtype=float)
        if x.ndim != 2 or min(x.shape) == 0 or not np.isfinite(x).all():
            raise ValueError("expected finite training feature rows")
        _, s, vt = np.linalg.svd(x, full_matrices=False)
        if len(s) < x.shape[1] or s[-1] <= np.finfo(float).eps * max(x.shape) * s[0]:
            raise ValueError("full column rank is required for this diagnostic")
        basis = vt / s[:, None]
        projection = np.einsum("fd,rd->rf", basis, x, optimize=False)
        scores = np.sort(np.einsum("rf,rf->r", projection, projection))
        basis.setflags(write=False)
        scores.setflags(write=False)
        return cls(basis, scores)

    def score(self, feature_rows):
        rows = np.asarray(feature_rows, dtype=float)
        if rows.ndim < 2 or rows.shape[-1] != self.basis.shape[1] or not np.isfinite(rows).all():
            raise ValueError("expected complete finite issue-time feature rows")
        with np.errstate(over="ignore", invalid="ignore"):
            z = np.einsum("...d,fd->...f", rows, self.basis, optimize=False)
            scores = np.einsum("...f,...f->...", z, z)
        if not np.isfinite(scores).all():
            raise ValueError("nonfinite leverage for these issue-time feature rows")
        return scores


def rank_curve(scores, clipped, beats_fixed, sorted_training):
    """Count signed paths for every empirical training cutoff; equality does not trigger."""
    h, clips, better, training = map(np.asarray, (scores, clipped, beats_fixed, sorted_training))
    if (
        h.ndim != 2
        or min(h.shape) == 0
        or h.shape != clips.shape
        or clips.dtype != bool
        or better.shape != (len(h),)
        or better.dtype != bool
        or training.ndim != 1
        or not len(training)
        or not np.isfinite(h).all()
        or not np.isfinite(training).all()
        or np.any(np.diff(training) < 0)
    ):
        raise ValueError(
            "expected aligned path scores, clip flags, fixed comparisons and sorted training scores"
        )
    thresholds = np.unique(training)
    ranks = np.searchsorted(training, thresholds, side="right")
    pos = clips.any(axis=1)
    first = np.argmax(clips, axis=1)
    t = np.arange(h.shape[1])
    peak = h.max(axis=1)

    def counts(values):
        return len(values) - np.searchsorted(np.sort(values), thresholds, side="right")

    before = counts(np.where(t < first[:, None], h, -np.inf).max(axis=1)[pos])
    upto = counts(np.where(t <= first[:, None], h, -np.inf).max(axis=1)[pos])
    hit, nuisance = counts(peak[pos]), counts(peak[~pos])
    return {
        "threshold": thresholds,
        "training_rank": ranks,
        "before": before,
        "same": upto - before,
        "late": hit - upto,
        "miss": pos.sum() - hit,
        "nuisance": nuisance,
        "nuisance_beating_fixed": counts(peak[~pos & better]),
        "unflagged_without_clip": (~pos).sum() - nuisance,
    }


class FixedOpeningFallback:
    """Latched simulated return to each trajectory's first observed position target."""

    def __init__(self, maximum_training_score):
        if not np.isfinite(maximum_training_score) or maximum_training_score < 0:
            raise ValueError("expected finite nonnegative training maximum")
        self.maximum = maximum_training_score
        self.opening = self.active = None

    def apply(self, scores, receiver_positions, proposed):
        h, current, request = map(np.asarray, (scores, receiver_positions, proposed))
        if (
            current.ndim != 2
            or current.shape[1] != 3
            or current.shape != request.shape
            or h.shape != (len(current),)
            or not all(np.isfinite(x).all() for x in (h, current, request))
            or (self.active is not None and self.active.shape != h.shape)
        ):
            raise ValueError(
                "expected aligned finite issue scores, receiver positions and requests"
            )
        if self.opening is None:
            self.opening = current.copy()
            self.active = np.zeros(len(h), dtype=bool)
        self.active |= h > self.maximum
        return np.where(self.active[:, None], self.opening - current, request)
