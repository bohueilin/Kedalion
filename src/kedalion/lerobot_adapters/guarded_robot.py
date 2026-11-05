"""Per-tick guard between any action source and the follower (design 3.5, 3.10; Table 8b).

GuardedRobot wraps an object with the lerobot Robot surface (normally a SidecarRobot around a
BiSOFollower) and, on every send_action: clamps each target against the last applied target
(kedalion.safety.limiter.clamp_step), screens the clamped target with an optional cage check
(OK / SLOW / HOLD), and honours an enabling input. Any HOLD reaction latches q_hold = the last
applied target and re-sends it every tick (Table 8b HOLD); the latch clears only when a new
GuardedRobot is built (operator ACK starts a new session). A read timeout or bus error in
get_observation becomes a HOLD instead of an exception that would end in torque-off (Table 5).
The policy and the operator never see the unguarded path. No lerobot import here.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from kedalion.bringup.liveness_ticks import liveness_tick
from kedalion.safety.limiter import clamp_step

SLOW_SPEED_FACTOR = 0.5  # appendix Table 8a S9: "halve speed at 2x threshold"
_READ_ERRORS = (TimeoutError, ConnectionError)
_HOLD_REACTIONS = {"HOLD", "FAULT"}


class GuardedRobot:
    def __init__(
        self,
        inner: Any,
        caps: dict[str, float],
        cage_check: Callable[[dict[str, float]], str] | None = None,
        liveness: Any | None = None,
        enable_input: Callable[[], bool] = lambda: True,
        clamp: Callable = clamp_step,
        slot_ns: int | None = None,
    ) -> None:
        self.inner = inner
        self._caps = dict(caps)
        self._cage_check = cage_check
        self._liveness = liveness
        self._slot_ns = slot_ns
        self._enable_input = enable_input
        self._clamp = clamp
        self._last_obs: dict[str, Any] | None = None
        self._last_sent: dict[str, float] | None = None
        self.hold_reason: str | None = None

    name = property(lambda self: self.inner.name)
    robot_type = property(lambda self: getattr(self.inner, "robot_type", self.inner.name))
    observation_features = property(lambda self: self.inner.observation_features)
    action_features = property(lambda self: self.inner.action_features)
    cameras = property(lambda self: getattr(self.inner, "cameras", {}))
    is_connected = property(lambda self: self.inner.is_connected)
    is_calibrated = property(lambda self: self.inner.is_calibrated)

    def connect(self, calibrate: bool = False) -> None:
        self.inner.connect(calibrate=calibrate)

    def disconnect(self) -> None:
        self.inner.disconnect()

    @property
    def holding(self) -> bool:
        return self.hold_reason is not None

    def _latch(self, reason: str) -> None:
        if self.hold_reason is None:
            self.hold_reason = reason

    def get_observation(self) -> dict[str, Any]:
        try:
            obs = self.inner.get_observation()
        except _READ_ERRORS as error:
            if self._last_obs is None:
                raise
            self._latch("FRAME_STALE" if isinstance(error, TimeoutError) else "READ_FAIL")
            return dict(self._last_obs)
        last_tick = getattr(self.inner, "last_tick", None)
        if self._liveness is not None and last_tick is not None:
            reaction = str(self._liveness.observe(liveness_tick(last_tick, self._slot_ns)))
            if reaction in _HOLD_REACTIONS:
                self._latch(f"LIVENESS_{reaction}")
        self._last_obs = obs
        return obs

    def send_action(self, action: dict[str, Any]) -> dict[str, Any]:
        proposed = {k: float(v) for k, v in action.items() if k in self._caps}
        if self._last_sent is None:
            present = self._last_obs or {}
            self._last_sent = {k: float(present.get(k, v)) for k, v in proposed.items()}
        flags: list[str] = []
        if not self._enable_input():
            self._latch("ENABLE_RELEASED")
        if self.holding:
            target = dict(self._last_sent)
            flags.append(f"HOLD_{self.hold_reason}")
        else:
            target, clamped = self._clamp(self._last_sent, proposed, self._caps)
            if clamped:
                flags.append("SLEW_CLAMP")
            response = self._cage_check(target) if self._cage_check else "OK"
            if response == "SLOW":
                slow = {k: c * SLOW_SPEED_FACTOR for k, c in self._caps.items()}
                target, _ = self._clamp(self._last_sent, proposed, slow)
                flags.append("CAGE_SLOW")
            elif response == "HOLD":
                self._latch("CAGE_HIT")
                target = dict(self._last_sent)
                flags.append("HOLD_CAGE_HIT")
        if hasattr(self.inner, "note"):
            self.inner.note(raw=proposed, flags=flags)
        sent = self.inner.send_action(target)
        self._last_sent = {k: float(sent[k]) for k in target}
        return sent
