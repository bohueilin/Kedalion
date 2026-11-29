"""Causal one-tick age and encoder-grid perturbations for generated joint observations."""

import numpy as np


class JointSampler:
    def __init__(self, *, arm_age, step_deg, phase_fraction=0):
        if (
            len(arm_age) != 2
            or any(type(v) is not int or v not in (0, 1) for v in arm_age)
            or phase_fraction not in (0, 0.5)
            or (step_deg is None and phase_fraction)
            or (step_deg is not None and (not np.isfinite(step_deg) or step_deg <= 0))
        ):
            raise ValueError("unsupported read age or model encoder grid")
        self.arm_age = tuple(arm_age)
        self.step = step_deg
        self.phase = phase_fraction
        self.previous = None
        self.tick = 0

    def observe(self, radians):
        q = np.asarray(radians)
        if q.ndim != 2 or not len(q) or q.shape[1] != 6 or not np.isfinite(q).all():
            raise ValueError("expected a finite batch of six original model readings")
        if self.previous is not None and self.previous.shape != q.shape:
            raise ValueError("batch membership changed during a model read stream")
        if self.step is None:
            sample = q.copy()
        else:
            bins = np.rint(np.rad2deg(q) / self.step - self.phase)
            sample = np.deg2rad((bins + self.phase) * self.step)
        sensed = sample.copy()
        if self.previous is not None:
            for arm, age in enumerate(self.arm_age):
                if age:
                    cols = slice(3 * arm, 3 * arm + 3)
                    sensed[:, cols] = self.previous[:, cols]
        times = tuple(max(0, self.tick - age) for age in self.arm_age)
        self.previous = sample
        self.tick += 1
        return sensed, times
