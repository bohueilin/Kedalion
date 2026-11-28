"""One-boundary forecasts from ordered, synchronous simulated donor gripperframe observations."""

import numpy as np


class DonorForecast:
    """Each row stays with one episode. Reset the history before any new episode roster."""

    def __init__(self, method):
        if method not in ("current", "causal_velocity", "reversed_velocity"):
            raise ValueError("choose a causal method using current or previous donor position")
        self.method = method
        self.previous = None

    def reset(self):
        self.previous = None

    def predict(self, current):
        """Return the predicted change in model-world metres over the next equal time interval."""
        current = np.asarray(current, dtype=float)
        if (
            current.ndim != 2
            or not len(current)
            or current.shape[1] != 3
            or not np.isfinite(current).all()
        ):
            raise ValueError("expected an ordered batch of finite XYZ donor points")
        if self.previous is not None and self.previous.shape != current.shape:
            raise ValueError("expected the same episode roster until reset")
        if self.previous is None or self.method == "current":
            prediction = np.zeros_like(current)
        elif self.method == "causal_velocity":
            prediction = current - self.previous
        else:
            prediction = self.previous - current
        self.previous = current.copy()
        return prediction


def decision_masks(shape):
    """Frozen offline scoring subsets. These schedules are unavailable to the causal predictor."""
    turns = {
        "sine": (8, 24),
        "triangle": (8, 24),
        "dwell": (4, 12, 20, 28),
        "harmonics": (3, 4, 8, 12, 13, 19, 20, 24, 28, 29),
    }
    tick = np.arange(32)
    if shape not in turns:
        raise ValueError("unknown donor waveform")
    first = tick == 0
    boundary = np.isin(tick, turns[shape])
    dwell = ((4 <= tick) & (tick < 12) | (20 <= tick) & (tick < 28)) & (shape == "dwell")
    return {
        "all": np.ones(32, dtype=bool),
        "first": first,
        "with_history": ~first,
        "turn_boundary": boundary,
        "dwell_only": dwell,
        "other": ~(first | boundary | dwell),
    }
