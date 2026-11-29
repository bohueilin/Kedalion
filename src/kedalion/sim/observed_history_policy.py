"""Original-unit history features for behavioral cloning on the paired kinematic fixture."""

import numpy as np


def _features(q, prev, start, history, initial):
    columns = [np.ones((*q.shape[:-1], 1)), q]
    if history:
        columns.append(q - prev)
    if initial:
        columns.append(start - q)
    return np.concatenate(columns, axis=-1)


def fit_observed_feedback(positions, *, history, initial, posture_terms=None):
    q = np.asarray(positions)
    if (
        q.ndim != 3
        or not len(q)
        or q.shape[1] < 2
        or q.shape[2] != 6
        or q.dtype != np.float32
        or not np.isfinite(q).all()
    ):
        raise ValueError("expected original finite six-coordinate float32 episodes")
    q = q.astype(float)
    current = q[:, :-1]
    prev = np.concatenate([current[:, :1], current[:, :-1]], axis=1)
    rows = _features(current, prev, q[:, :1], history, initial)
    if posture_terms is not None:
        if not (history and initial):
            raise ValueError("posture interactions require both observed history inputs")
        rows = posture_terms.expand(rows)
    x = rows.reshape(-1, rows.shape[-1])
    y = (q[:, 1:] - current).reshape(-1, 6)
    weights, _, rank, singular = np.linalg.lstsq(x, y, rcond=None)
    return {"coefficients": weights, "rank": int(rank), "singular": singular, "rows": len(x)}


class ObservedHistoryPolicy:
    """One instance per generated rollout. The first received posture anchors its own episode."""

    def __init__(self, coefficients, *, history, initial, posture_terms=None):
        self.history, self.initial = history, initial
        self.weights = None if coefficients is None else np.asarray(coefficients)
        width = 7 + 6 * int(history) + 6 * int(initial)
        self.posture_terms = posture_terms
        if posture_terms is not None:
            if not (history and initial) or self.weights is None:
                raise ValueError(
                    "posture interactions require a fit and both observed history inputs"
                )
            width = posture_terms.width
        if self.weights is not None and (
            self.weights.shape != (width, 6) or not np.isfinite(self.weights).all()
        ):
            raise ValueError("incorrect dimensions or values in the fitted coefficients")
        self.previous = self.opening = None
        self.issue_features = []

    def __call__(self, observation):
        paired = np.asarray(observation["paired"])
        if paired.ndim != 2 or not len(paired) or paired.shape[1] < 6:
            raise ValueError("expected the observed donor and receiver posture")
        current = np.rad2deg(paired[:, :6]).astype(np.float32).astype(float)
        if not np.isfinite(current).all():
            raise ValueError("nonfinite current observation")
        if self.opening is None:
            self.opening = current.copy()
            self.previous = current.copy()
        if self.previous.shape != current.shape:
            raise ValueError("original batch membership must be preserved across ticks")
        x = _features(current, self.previous, self.opening, self.history, self.initial)
        if self.posture_terms is not None:
            x = self.posture_terms.expand(x)
        # Some Accelerate BLAS calls leave floating-point flags set after finite matmuls.
        # Check the actual array before retaining this observation or returning an increment.
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            delta = current - self.previous if self.weights is None else x @ self.weights
        if not np.isfinite(delta).all():
            raise ValueError("nonfinite fitted joint increment")
        self.issue_features.append(x)
        self.previous = current
        # Residual in observed joint degrees, applied as an increment to the realized posture.
        return np.deg2rad(delta[:, 3:6])
