"""Matched first-decision fitted baselines for generated, visibly instructed motion."""

from dataclasses import dataclass

import numpy as np

_PREFIX = b"P5\n64 48\n255\n"


def contrast_mass(pgm):
    """Return summed contrast normalized to the strongest pixel, including zero for blank."""
    if (
        not isinstance(pgm, bytes)
        or not pgm.startswith(_PREFIX)
        or len(pgm) != len(_PREFIX) + 48 * 64
    ):
        raise ValueError("expected a full 64 by 48 registered grayscale PGM crop")
    pixels = np.frombuffer(pgm[len(_PREFIX) :], dtype=np.uint8).astype(float)
    delta = np.abs(pixels - pixels[0])
    return float(delta.sum() / max(float(delta.max()), 1.0))


def _observations(histories, pictures):
    q = np.asarray(histories, dtype=float)
    if (
        q.ndim != 3
        or q.shape[1:] != (2, 6)
        or len(q) == 0
        or len(pictures) != len(q)
        or not np.isfinite(q).all()
    ):
        raise ValueError("expected aligned finite two-pose histories and cue crops")
    return q, np.array([contrast_mass(p) for p in pictures])


def _features(q, ink, mean, scale):
    z = (q[:, 0] - mean) / scale
    movement = np.rad2deg(q[:, 1, :3] - q[:, 0, :3])
    products = (z[:, :, None] * movement[:, None, :]).reshape(len(q), 18)
    x = np.column_stack((np.ones(len(q)), z, movement, products))
    return x, np.column_stack((x, x * ink[:, None]))


@dataclass(frozen=True)
class CueMotionFit:
    mean: np.ndarray
    scale: np.ndarray
    state_weights: np.ndarray
    pixel_weights: np.ndarray

    @classmethod
    def fit(cls, histories, pictures, targets_deg):
        q, ink = _observations(histories, pictures)
        targets = np.asarray(targets_deg, dtype=float)
        if targets.shape != (len(q), 3) or not np.isfinite(targets).all():
            raise ValueError("expected aligned finite three-motor target increments in degrees")
        mean = q[:, 0].mean(axis=0)
        scale = q[:, 0].std(axis=0)
        scale[scale == 0] = 1.0
        x, v = _features(q, ink, mean, scale)
        return cls(
            mean,
            scale,
            np.linalg.lstsq(x, targets, rcond=None)[0],
            np.linalg.lstsq(v, targets, rcond=None)[0],
        )

    def predict(self, histories, pictures):
        q, ink = _observations(histories, pictures)
        x, v = _features(q, ink, self.mean, self.scale)
        state = np.einsum("nj,jk->nk", x, self.state_weights, optimize=False)
        visual = np.einsum("nj,jk->nk", v, self.pixel_weights, optimize=False)
        if not np.isfinite(state).all() or not np.isfinite(visual).all():
            raise ValueError("nonfinite prediction in original action units")
        return state, visual
