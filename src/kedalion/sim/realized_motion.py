"""Tick-aligned observed movement for generated policies that consume queued actions."""

import numpy as np

from kedalion.bringup.causal_residual_features import ACTIVE


class RealizedMotion:
    def __init__(self):
        self._next_tick = 0
        self._episodes = None
        self._previous = None

    def observe(self, tick, episode_ids, state):
        """Return the six proximal changes since the previous read of these episodes."""
        if type(tick) is not int or tick != self._next_tick:
            raise ValueError("expected the next consecutive observation tick")
        ids = np.asarray(episode_ids)
        if (
            ids.ndim != 1
            or ids.dtype.kind not in "iu"
            or not ids.size
            or np.any(ids < 0)
            or len(np.unique(ids)) != len(ids)
            or (self._episodes is not None and not np.array_equal(self._episodes, ids))
        ):
            raise ValueError("expected distinct original episode identities in the same order")
        q = np.asarray(state)
        if q.dtype != np.float32 or q.shape != (len(ids), 12) or not np.isfinite(q).all():
            raise ValueError("expected twelve finite float32 readings for each episode")
        current = q[:, ACTIVE].copy()
        with np.errstate(over="ignore"):
            delta = np.zeros_like(current) if self._previous is None else current - self._previous
        if not np.isfinite(delta).all():
            raise ValueError("nonfinite difference between realized readings")
        if self._episodes is None:
            self._episodes = ids.copy()
        self._previous = current
        self._next_tick += 1
        return delta
