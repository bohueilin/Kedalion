"""Study slew in three simulated receiver joints using the published pre-pilot mode priors."""

import numpy as np

from kedalion.safety.clamp_monitor import ClampMonitor
from kedalion.safety.limiter import clamp_step
from kedalion.safety.states import Event

JOINTS = ("right_shoulder_pan.pos", "right_shoulder_lift.pos", "right_elbow_flex.pos")


class ReceiverSlew:
    """A study wrapper. Each signed episode has its own last sent target and TELEOP monitor."""

    def __init__(self, policy, config, regime, ranges_rad):
        modes = {"teleop": "TELEOP", "autonomous_cap_only": "AUTONOMOUS"}
        if regime not in modes:
            raise ValueError("unknown simulation slew regime")
        box = np.rad2deg(np.asarray(ranges_rad, dtype=float))
        if box.shape != (3, 2) or not np.isfinite(box).all() or np.any(box[:, 0] >= box[:, 1]):
            raise ValueError("expected three finite joint ranges")
        self.policy, self.config, self.regime, self.box = policy, config, regime, box
        self.caps = dict.fromkeys(JOINTS, float(config.modes[modes[regime]].arm))
        self.last = self.held = None
        self.monitors = []
        self.records = []

    def __call__(self, observation):
        paired = np.asarray(observation["paired"], dtype=float)
        if paired.ndim != 2 or paired.shape[1] < 6 or not len(paired):
            raise ValueError("expected three finite current receiver coordinates")
        measured = np.rad2deg(paired[:, 3:6])
        if not np.isfinite(measured).all():
            raise ValueError("expected three finite current receiver coordinates")
        if self.last is not None and self.last.shape != measured.shape:
            raise ValueError("preserve original episode batch")
        delta = np.rad2deg(np.asarray(self.policy(observation), dtype=float))
        if delta.shape != measured.shape or not np.isfinite(delta).all():
            raise ValueError("expected finite receiver increments")
        if self.last is None:
            self.last = measured.copy()
            self.held = np.zeros(len(measured), dtype=bool)
            if self.regime == "teleop":
                # The actual pre-pilot TELEOP monitor has the class-A rule and no warning threshold.
                self.monitors = [
                    ClampMonitor(self.config.clamp_monitor, self.config.loop_hz, warning=False)
                    for _ in measured
                ]
        proposed = measured + delta
        active = ~self.held
        previous = self.last.copy()
        candidate = previous.copy()
        hits = np.zeros_like(previous, dtype=bool)
        new_hold = np.zeros(len(measured), dtype=bool)
        for i in np.flatnonzero(active):
            cmd, clipped = clamp_step(
                dict(zip(JOINTS, previous[i], strict=True)),
                dict(zip(JOINTS, proposed[i], strict=True)),
                self.caps,
            )
            candidate[i] = [cmd[j] for j in JOINTS]
            hits[i] = [j in clipped for j in JOINTS]
            if self.monitors:
                signal = self.monitors[i].observe(
                    clipped, float(abs(proposed[i] - measured[i]).max())
                )
                new_hold[i] = signal == Event.CLAMP_SATURATED
        self.held |= new_hold
        self.last = np.where(
            self.held[:, None], previous, np.clip(candidate, self.box[:, 0], self.box[:, 1])
        )
        self.records.append(
            {
                "measured_deg": measured,
                "original_deg": proposed,
                "last_sent_deg": previous,
                "candidate_deg": candidate,
                "sent_deg": self.last.copy(),
                "clamped": hits,
                "active_before": active,
                "new_hold": new_hold,
            }
        )
        return np.deg2rad(self.last - measured)
