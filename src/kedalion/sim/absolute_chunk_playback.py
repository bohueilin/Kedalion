"""Execute absolute RGB policy targets on the relative-motion model's proximal receiver."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class PlaybackStep:
    issue_tick: int
    horizon: int


class AbsoluteChunkPlayback:
    """A new instance represents one fixed batch of simulated episodes.

    The model predictor returns postprocessed action chunks in dataset motor order.
    Only the three receiver proximal coordinates are executed. The simulation plant
    clips the absolute request and applies the chosen response fraction.
    """

    def __init__(self, predict, *, actions_per_request):
        if type(actions_per_request) is not int or actions_per_request < 1:
            raise ValueError("actions per request must be a positive integer")
        self.predict = predict
        self.actions_per_request = actions_per_request
        self.steps = []
        self.chunks = []

    def __call__(self, observations):
        pose = np.asarray(observations["paired"])
        if pose.ndim != 2 or pose.shape[1] != 12 or not len(pose) or not np.isfinite(pose).all():
            raise ValueError("expected complete finite paired model observations")
        if self.chunks and len(pose) != self.chunks[0].shape[0]:
            raise ValueError("simulated episode batch size changed during playback")
        tick = len(self.steps)
        horizon = tick % self.actions_per_request
        if horizon == 0:
            chunk = np.asarray(self.predict(observations))
            if (
                chunk.ndim != 3
                or chunk.shape[0] != len(pose)
                or chunk.shape[1] < self.actions_per_request
                or chunk.shape[2] != 12
                or chunk.dtype.kind != "f"
                or not np.isfinite(chunk).all()
            ):
                raise ValueError("expected a complete finite absolute action chunk per episode")
            self.chunks.append(chunk.copy())
        # Convert the absolute target first, then subtract the current receiver pose.
        target = np.deg2rad(self.chunks[-1][:, horizon, 6:9].astype(np.float64))
        self.steps.append(PlaybackStep(tick - horizon, horizon))
        return target - pose[:, 3:6]
