"""Derives CLAMP_COUNTER, COUNTER_CLEAR and CLAMP_SATURATED from per-tick clamp results.

Saturation (Table 8b class A): >= N consecutive clamped ticks while the action-to-position
gap abs(a - q) has not decreased since the run began, or more than a fraction of the ticks
in a 1 s window clamped. The warning counter is windowed, not per cycle, to avoid chatter
(Table 8c SOFT_CLAMP_WARNING row); its threshold is TBD-measure until the pilot sets it.
"""

from collections import deque

from kedalion.safety.config import measured
from kedalion.safety.limiter import ClampMonitorConfig
from kedalion.safety.states import Event


class ClampMonitor:
    def __init__(self, cfg: ClampMonitorConfig, loop_hz: int, *, warning: bool = True) -> None:
        self._window: deque[bool] = deque(maxlen=round(cfg.saturation_window_s * loop_hz))
        self._run_needed = cfg.saturation_consecutive_ticks
        self._fraction = cfg.saturation_window_fraction
        # TELEOP may precede the pilot; disabling its unmeasured warning never disables
        # Table 8b saturation. AUTONOMOUS preflight requires the measured warning.
        self._warn_at = (
            measured(
                cfg.warning_clamped_ticks_in_window, "clamp_monitor.warning_clamped_ticks_in_window"
            )
            if warning
            else None
        )
        self.reset()

    def reset(self) -> None:
        """Call on every entry to AUTONOMOUS_SUPERVISED."""
        self._window.clear()
        self._run = 0
        self._run_start_gap = 0.0
        self._warning = False

    def observe(self, clamped: set[str], gap: float) -> Event | None:
        """gap = max over motors of abs(proposed action - measured position) this tick."""
        hit = bool(clamped)
        self._window.append(hit)
        if hit:
            if self._run == 0:
                self._run_start_gap = gap
            self._run += 1
        else:
            self._run = 0
        count = sum(self._window)
        stuck = self._run >= self._run_needed and gap >= self._run_start_gap
        if stuck or count > self._fraction * self._window.maxlen:
            return Event.CLAMP_SATURATED
        if self._warn_at is not None and not self._warning and count >= self._warn_at:
            self._warning = True
            return Event.CLAMP_COUNTER
        if self._warning and count == 0:
            self._warning = False
            return Event.COUNTER_CLEAR
        return None
