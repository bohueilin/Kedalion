"""Posture-dependent motion features fitted only from generated training coordinates."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class PostureTerms:
    mean: np.ndarray
    scale: np.ndarray
    recent: bool
    opening: bool

    @classmethod
    def from_observations(cls, positions, *, recent, opening):
        q = np.asarray(positions)
        if (
            q.ndim != 3
            or not len(q)
            or q.shape[1] < 2
            or q.shape[2] != 6
            or q.dtype != np.float32
            or not np.isfinite(q).all()
        ):
            raise ValueError("expected complete finite float32 training episodes")
        # The last read is an outcome, never an issue-time training row.
        rows = q[:, :-1].reshape(-1, 6).astype(float)
        mean, scale = rows.mean(0), rows.std(0)
        scale[scale == 0] = 1
        mean.setflags(write=False)
        scale.setflags(write=False)
        return cls(mean, scale, recent, opening)

    @property
    def width(self):
        return 19 + 36 * (int(self.recent) + int(self.opening))

    def expand(self, base):
        x = np.asarray(base)
        if x.ndim < 2 or x.shape[-1] != 19 or not np.isfinite(x).all():
            raise ValueError("expected current posture, previous motion and opening displacement")
        if not self.recent and not self.opening:
            return x
        posture = (x[..., 1:7] - self.mean) / self.scale
        terms = [x]
        for enabled, cols in ((self.recent, slice(7, 13)), (self.opening, slice(13, 19))):
            if enabled:
                product = posture[..., :, None] * x[..., None, cols]
                terms.append(product.reshape(x.shape[:-1] + (36,)))
        return np.concatenate(terms, axis=-1)
