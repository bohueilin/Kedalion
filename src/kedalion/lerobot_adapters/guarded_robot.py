"""Per-tick guard between any action source and the follower (design 3.5, 3.10; Table 8b).

GuardedRobot wraps an object with the lerobot Robot surface (normally a SidecarRobot around a
BiSOFollower) and, on every send_action: clamps each target against the last applied target
(kedalion.safety.limiter.clamp_step), screens the clamped target with an optional cage check
(OK / SLOW / HOLD), and honours an enabling input. Any HOLD reaction latches q_hold = the last
applied target and re-sends it every tick (Table 8b HOLD). A read timeout or bus error in
get_observation becomes a HOLD instead of an exception that would end in torque-off (Table 5).

Without a supervisor the latch clears only when a new GuardedRobot is built. With a
kedalion.bringup.supervision.Supervisor, G5's state machine is the state: every reaction goes
through it (liveness, cage, enabling input, the 1 Hz telemetry and Status of Table 8a S8/S14,
the policy deadline and grace of Table 8e rows 4 and 7, runtime clamp saturation across
chunks and the measured warning counter (Table 8b/8c), the class C pinch latch of Table 8b,
which opens the latched gripper in the held target), PARKING streams G5's PARK step, PARKED
calls `release` (torque off, Table 8c) and sends nothing more, `on_mode` writes and reads back
the session registers whenever the state's mode changes (D-09; HOLD keeps them, Table 8b), and
resume() clears the latch after the operator's ACK has brought the machine back to a streaming
state. supervise() attaches the supervisor after connect(), once the session registers are
written, with `estop_open` (the Table 8a S1 monitoring contact: open latches E_STOP_ACTIVE
through Supervisor.cut, Table 8b CUT, and nothing more is sent) and `on_tick` (loop progress for
the D-08 heartbeat, McuLink.feed). After the first failed bus read no goal is written again in
the session (Table 8e row 6: a Goal_Position write would switch a re-powered servo on, Table 2
addr 40), and the failed reads feed the liveness monitor (Table 5: 5 ticks -> FAULT_LATCHED).
hold_tick() is a tick without a fresh action (the policy is late): the deadline is checked and
q_hold re-sent.
The policy and the operator never see the unguarded path. No lerobot import here.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from kedalion.bringup.liveness_ticks import liveness_tick
from kedalion.bringup.supervision import STREAMING, TORQUE_OFF, Level, Supervisor
from kedalion.safety.clamp_monitor import ClampMonitor
from kedalion.safety.config import TBD
from kedalion.safety.limiter import MODE_FOR_STATE, clamp_step, is_gripper
from kedalion.safety.states import Event, Owner, State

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
        *,
        supervisor: Supervisor | None = None,
        commissioning_profile: str | None = None,
        release: Callable[[State], None] | None = None,
        on_mode: Callable[[str], None] | None = None,
        estop_open: Callable[[], bool] = lambda: False,
        on_tick: Callable[[], None] = lambda: None,
        clock: Callable[[], int] = time.perf_counter_ns,
    ) -> None:
        if commissioning_profile not in (None, "TELEOP", "AUTONOMOUS"):
            raise ValueError("commissioning profile must be TELEOP or AUTONOMOUS")
        self._commissioning_profile = commissioning_profile
        self.inner = inner
        self._caps = dict(caps)
        self._cage_check = cage_check
        self._liveness = liveness
        self._slot_ns = slot_ns
        self._enable_input = enable_input
        self._clamp = clamp
        self._clock = clock
        self._last_obs: dict[str, Any] | None = None
        self._last_sent: dict[str, float] | None = None
        self._observed: Any = None
        self._t_fresh: int | None = None
        self._released = False
        self._bus_lost = False
        self.ticks = 0
        self.flags: list[str] = []
        self.hold_reason: str | None = None
        self.supervise(supervisor, release, on_mode, estop_open=estop_open, on_tick=on_tick)

    def supervise(
        self,
        supervisor: Supervisor | None,
        release: Callable[[State], None] | None = None,
        on_mode: Callable[[str], None] | None = None,
        *,
        estop_open: Callable[[], bool] = lambda: False,
        on_tick: Callable[[], None] = lambda: None,
    ) -> None:
        self._supervisor, self._release, self._on_mode = supervisor, release, on_mode
        self._estop_open, self._on_tick = estop_open, on_tick  # McuLink: S1 contact, D-08 feed
        self._mode = self._profile_for_state(supervisor.state) if supervisor is not None else None
        self._clamp_monitor = None
        if supervisor is not None:
            if self._mode is not None and (
                isinstance(supervisor.limits.measured_caps, dict) or self._commissioning_profile
            ):
                self._caps = supervisor.limits.caps_for_mode(self._mode, self._caps)
            cfg = supervisor.limits.clamp_monitor
            self._clamp_monitor = ClampMonitor(
                cfg, supervisor.limits.loop_hz, warning=cfg.warning_clamped_ticks_in_window != TBD
            )

    liveness_reaction = "NONE"  # the last Table 5 reaction; SKIP_INFERENCE gates the policy feed
    bus_lost = property(lambda self: self._bus_lost)  # a session latch; no PARK can write
    caps = property(lambda self: dict(self._caps))
    cage = property(lambda self: self._cage_check)
    supervisor = property(lambda self: self._supervisor)
    last_applied = property(lambda self: dict(self._last_sent or {}))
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
    def torque_released(self) -> bool:
        """The configured torque-release callback returned successfully."""
        return self._released

    @property
    def holding(self) -> bool:
        if self._bus_lost:
            return True
        if self._supervisor is not None:
            return self._supervisor.state not in STREAMING
        return self.hold_reason is not None

    def _react(self, level: Level, reason: str) -> None:
        if self.hold_reason is None:
            self.hold_reason = reason.split(":")[0]
        if self._supervisor is None:
            return
        machine = self._supervisor.machine
        if reason == "ENABLE_RELEASED" and machine.can_fire(Event.ENABLE_RELEASED):
            machine.fire(Event.ENABLE_RELEASED, Owner.OPERATOR, reason_code=reason)
        else:
            self._supervisor.react(level, reason, self.ticks)

    def _latch(self, reason: str) -> None:
        self._react(Level.HOLD, reason)

    def check_estop(self) -> None:
        """Table 8b CUT: the open S1 monitoring contact latches E_STOP_ACTIVE (Table 8c)."""
        if self._supervisor is not None and self._estop_open():
            self._supervisor.cut("S1 monitoring contact open", self.ticks)
            self.hold_reason = self.hold_reason or "ESTOP_PRESSED"

    def _live(self, raw_tick: dict[str, Any]) -> None:
        reaction = str(self._liveness.observe(liveness_tick(raw_tick, self._slot_ns)))
        self.liveness_reaction = reaction
        if reaction in _HOLD_REACTIONS:
            self._react(Level(reaction), f"LIVENESS_{reaction}")

    def get_observation(self) -> dict[str, Any]:
        self.check_estop()
        try:
            obs = self.inner.get_observation()
        except _READ_ERRORS as error:
            if self._last_obs is None:
                raise
            stale = isinstance(error, TimeoutError)
            self._latch("FRAME_STALE" if stale else "READ_FAIL")
            self._bus_lost = self._bus_lost or not stale  # Table 8e row 6
            failed_tick = getattr(self.inner, "last_tick", None)  # SidecarRobot's READ_FAIL tick
            if self._liveness is not None and failed_tick is not None:  # Table 5: 5 -> FAULT
                self._live(failed_tick)
            return dict(self._last_obs)
        last_tick = getattr(self.inner, "last_tick", None)
        current = getattr(self.inner, "pending_tick", None)
        if current is not None:
            failed = isinstance(current.get("status_byte"), str) or any(
                isinstance(v, str) for v in (current.get("telemetry") or {}).values()
            )
            if failed:
                self._bus_lost = True
                self._latch("READ_FAIL")
            # Keep the completed tick's work duration, but check this observation's
            # camera age and read failures before dispatch (Table 8e row 6 / Table 5).
            live_tick = dict(last_tick or current)
            for field in ("read_error", "status_byte", "telemetry"):
                live_tick[field] = current.get(field)
            for field in list(live_tick):
                if field.startswith("t_cam_"):
                    del live_tick[field]
            live_tick.update({k: v for k, v in current.items() if k.startswith("t_cam_")})
            last_tick = current
        else:
            live_tick = last_tick
        if self._liveness is not None and live_tick is not None:
            self._live(live_tick)
        if (
            self._supervisor is not None
            and last_tick is not None
            and last_tick is not self._observed
        ):
            self._observed = last_tick
            level, _ = self._supervisor.observe(last_tick, self.ticks)
            if level in (Level.WARN, Level.NO_NEW_EPISODE):
                self.flags.append(f"TEMP_{level}")
            opened = self._supervisor.pinch_check(last_tick, self._last_sent or {}, self.ticks)
            if opened and self._last_sent is not None:
                self._last_sent.update(opened)  # Table 8b class C: HOLD re-sends the open jaws
                self.flags.append("PINCH_RELEASE")
        if self._supervisor is not None and self._last_sent is not None and self.state in STREAMING:
            bounds = self._supervisor.limits.tracking_error
            errors = {
                k: abs(self._last_sent[k] - float(obs[k]))
                for k in self._last_sent
                if not is_gripper(k)
            }
            if current is not None:
                current["tracking_error"] = errors
            exceeded = (
                any(error > bounds[k.removesuffix(".pos")] for k, error in errors.items())
                if isinstance(bounds, dict)
                else any(errors.values())
            )
            if exceeded:
                self.flags.append("TRACKING_ERROR")
                if isinstance(bounds, dict):
                    self._latch("TRACKING_ERROR")  # D-F: arm-only class A after the pilot freeze
        self._last_obs = obs
        return obs

    @property
    def state(self) -> State | None:
        return self._supervisor.state if self._supervisor is not None else None

    def episode_start_refusal(self, telemetry: dict | None = None) -> str | None:
        """Why no new episode may start (Table 8a S8), or None; needs a supervisor."""
        if self._supervisor is None:
            return None
        return self._supervisor.episode_start_refusal(telemetry)

    def idle(self) -> None:
        """The driver pauses the loop on purpose (an operator prompt, the thermal baseline): the
        followers keep the last applied goal and the deadline restarts at the next action."""
        self._t_fresh = None

    def resume(self) -> None:
        """After the operator's ACK returned the machine to a streaming state: clear the latch.
        A lost bus is not resumed: a new session's connect() writes and reads back the registers."""
        if self._supervisor is None or self._supervisor.state not in STREAMING:
            raise RuntimeError("resume needs a supervisor machine back in a streaming state")
        if self._bus_lost:
            raise RuntimeError("a bus read failed in this session; start a new session")
        self.hold_reason, self._t_fresh = None, None
        if self._clamp_monitor is not None:
            self._clamp_monitor.reset()

    def send_action(self, action: dict[str, Any]) -> dict[str, Any]:
        """A fresh action from the policy or the leader arms."""
        proposed = {k: float(v) for k, v in action.items() if k in self._caps}
        now = self._clock()
        if self._supervisor is not None and self._t_fresh is not None:
            self._supervisor.deadline(self._t_fresh, now, self.ticks, fresh=True)
        self._t_fresh = now
        return self._apply(proposed)

    def mark(self, **fields: Any) -> None:
        """Pass tick fields to an inner SidecarRobot; a robot without one records nothing."""
        mark = getattr(self.inner, "mark", None)
        if mark is not None:
            mark(**fields)

    def hold_tick(self) -> dict[str, Any]:
        """A tick without a fresh action: deadline and grace checks, then q_hold (or PARK)."""
        if self._supervisor is not None and self._t_fresh is not None:
            self._supervisor.deadline(self._t_fresh, self._clock(), self.ticks, fresh=False)
        return self._apply(None)

    def _profile_for_state(self, state: State) -> str | None:
        # Row-2 commissioning can test AUTO limits without autonomous rollout authority.
        # Only TELEOP_RECORD is overridden; PARK/RECOVERY retain their actual profiles.
        if state is State.TELEOP_RECORD and self._commissioning_profile is not None:
            return self._commissioning_profile
        return MODE_FOR_STATE.get(state)

    def _mode_change(self, state: State) -> None:
        """D-09: the session registers follow the mode; a failed write falls back to HOLD."""
        mode = self._profile_for_state(state)
        if mode is None or mode == self._mode:
            return
        try:
            if self._on_mode is not None:
                self._on_mode(mode)
        except Exception as error:  # noqa: BLE001 (any write or read-back failure holds)
            reason = f"MODE_WRITE_FAILED:{mode} {type(error).__name__}"
            machine = self._supervisor.machine
            if machine.can_fire(Event.TIMEOUT_10S):  # PARKING falls back to HOLD (Table 8b)
                machine.fire(Event.TIMEOUT_10S, Owner.SUPERVISOR, reason_code=reason)
            else:
                self._react(Level.HOLD, reason)
        else:
            self._mode = mode  # only a written and read-back mode counts; a failed one is retried
            self._caps = self._supervisor.limits.caps_for_mode(mode, self._caps)

    def _watch_clamp(self, clamped: set[str], gap: float) -> None:
        """Table 8b/8c: one observation per streaming tick, after the nominal and cage clamp."""
        if self._clamp_monitor is None:
            return
        event = self._clamp_monitor.observe(clamped, gap)
        if event is Event.CLAMP_SATURATED:
            self._latch("CLAMP_SATURATED")
        elif event is not None and self._supervisor.machine.can_fire(event):
            self._supervisor.machine.fire(event, Owner.SUPERVISOR, reason_code=event.value)

    def commissioning_probe_directions(self):
        """Directions whose single nominal cap step fits the current FK bound; no goal writes."""
        eligible = []
        for key, cap in self._caps.items():
            for direction in (-1, 1):
                target = dict(self._last_sent) | {key: self._last_sent[key] + direction * cap}
                bounded, _ = self._clamp(self._last_sent, target, self._caps)
                if bounded == target:
                    eligible.append((key, direction))
        return eligible

    def _limit(self, last, proposed, caps):
        nominal, _ = clamp_step(last, proposed, caps)
        target, clamped = self._clamp(last, proposed, caps)
        self.commissioning_reduced |= target != nominal
        return target, clamped

    def _apply(self, proposed: dict[str, float] | None) -> dict[str, Any]:
        self.commissioning_reduced = False
        self._on_tick()
        if self._last_sent is None:
            present = self._last_obs or {}
            if proposed is None:
                self._last_sent = {k: float(present[k]) for k in self._caps}
            else:
                self._last_sent = {k: float(present.get(k, v)) for k, v in proposed.items()}
        flags, self.flags = self.flags, []
        self.check_estop()
        if not self._enable_input():
            self._latch("ENABLE_RELEASED")
        state = None
        if self._supervisor is not None:
            state = self._supervisor.begin_tick()
            self._mode_change(state)
            state = self._supervisor.state
            if self.hold_reason is None and state not in STREAMING and self._supervisor.reactions:
                self.hold_reason = self._supervisor.reactions[-1]["reason"].split(":")[0]
        if state is not None and state in TORQUE_OFF:
            sample_clock = getattr(self.inner, "capture_time_ns", None)
            state_stamp = (
                sample_clock()
                if sample_clock and getattr(self.inner, "pending_tick", None)
                else None
            )
            release_error = None
            released_now = False
            try:
                if not self._released and self._release is not None:
                    self._release(state)
                    self._released = True
                    released_now = True
            except BaseException as error:
                release_error = error
                flags.append("TORQUE_RELEASE_UNCONFIRMED")
                raise
            finally:
                try:
                    if hasattr(self.inner, "finish_without_action"):
                        try:
                            fields = {"selected_proposal": dict(proposed or {})}
                            if state_stamp is not None:
                                fields["t_state_sample_ns"] = state_stamp
                            if released_now or release_error is not None:
                                fields["release_confirmed"] = released_now
                            if release_error is not None:
                                fields["release_error"] = (
                                    f"{type(release_error).__name__}: {release_error}"
                                )
                            self.mark(**fields)
                        finally:
                            self.inner.finish_without_action([*flags, f"TORQUE_OFF_{state}"])
                except BaseException as error:
                    if release_error is None:
                        raise
                    release_error.add_note(
                        f"Terminal sidecar failure: {type(error).__name__}: {error}"
                    )
                finally:
                    self.ticks += 1
            return dict(self._last_sent)  # a Goal_Position write would switch torque on again
        if self._bus_lost:  # Table 8e row 6: zero goal writes after the first failed bus read;
            if state is State.PARKING:  # Table 8b PARK_THEN_RELEASE: HOLD on I/O failure
                machine = self._supervisor.machine
                machine.fire(Event.TIMEOUT_10S, Owner.SUPERVISOR, reason_code="READ_FAIL")
            elif self._supervisor is not None:
                self._supervisor.hold_tick(self.ticks)  # the HOLD bound still advances without I/O
            if hasattr(self.inner, "finish_without_action"):
                self.inner.finish_without_action([*flags, "HOLD_READ_FAIL"])
            self.ticks += 1
            return dict(self._last_sent)  # a write would switch a re-powered servo on (Table 2)
        if state is State.PARKING:
            target = self._supervisor.park_step(self._last_sent, self._last_obs or {}, self.ticks)
            target, _ = self._limit(self._last_sent, target, self._caps)
            flags.append("PARK")
        elif self.holding or proposed is None:
            target = dict(self._last_sent)
            flags.append(f"HOLD_{self.hold_reason}" if self.hold_reason else "NO_ACTION")
            if self._supervisor is not None:
                self._supervisor.hold_tick(self.ticks)
            if not self.holding:
                self._watch_clamp(set(), 0.0)  # no fresh target still ages the tick window
        else:
            target, clamped = self._limit(self._last_sent, proposed, self._caps)
            if clamped:
                flags.append("SLEW_CLAMP")
            response = self._cage_check(target) if self._cage_check and not self.holding else "OK"
            if response == "SLOW":
                slow = {k: c * SLOW_SPEED_FACTOR for k, c in self._caps.items()}
                target, clamped = self._limit(self._last_sent, proposed, slow)
                flags.append("CAGE_SLOW")
            elif response == "HOLD":
                self._latch("CAGE_HIT")
                target = dict(self._last_sent)
                flags.append("HOLD_CAGE_HIT")
            if not self.holding and self._clamp_monitor is not None:
                gap = max(abs(proposed[k] - self._last_obs[k]) for k in proposed)
                self._watch_clamp(clamped, gap)
                if self.holding:
                    target = dict(self._last_sent)
                    flags.append("HOLD_CLAMP_SATURATED")
        if self.commissioning_reduced:
            flags.append("COMMISSIONING_FK")
        if hasattr(self.inner, "note"):
            self.inner.note(raw=proposed if proposed is not None else {}, flags=flags)
        sent = self.inner.send_action(target)
        self._last_sent = {k: float(sent[k]) for k in target}
        self.ticks += 1
        return sent
