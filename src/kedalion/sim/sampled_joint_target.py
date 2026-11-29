"""Causal residual policy inputs and the absolute target they define in a simulated plant."""

import numpy as np


class SampledJointTarget:
    def __init__(self, policy, sampler, anchor):
        if anchor not in {"sensed", "live_increment"}:
            raise ValueError("unknown simulated target anchor")
        self.policy = policy
        self.sampler = sampler
        self.anchor = anchor
        self.history = []

    def __call__(self, observation):
        paired = np.asarray(observation["paired"])
        if paired.ndim != 2 or paired.shape[1] < 6:
            raise ValueError("expected batched donor and receiver coordinates")
        current = paired[:, 3:6]
        sensed, stamps = self.sampler.observe(paired[:, :6])
        delta = np.asarray(self.policy({"paired": sensed}), dtype=float)
        if delta.shape != current.shape or not np.isfinite(delta).all():
            raise ValueError("expected a finite increment for each receiving joint")
        origin = sensed[:, 3:6] if self.anchor == "sensed" else current
        target = origin + delta
        if not np.isfinite(target).all():
            raise ValueError("nonfinite simulated target")
        self.history.append(
            {
                "sensed": sensed.copy(),
                "source_ticks": stamps,
                "increment": delta.copy(),
                "target": target,
            }
        )
        # The plant takes increments at its current posture. The learner received only sensed.
        # Form the anchor change first so an identical anchor gives an exact zero correction.
        return delta + (origin - current)
