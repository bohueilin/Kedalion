"""GuardedRobot's supervisor reactions over G5's state machine (design 3.10, appendix Table 8).

SupervisorConfig reads configs/safety/supervisor.yaml. telemetry_level() classifies one sidecar
tick's 1 Hz telemetry and Status poll (Table 8a S8 and S14, Table 2 addr 62/63/65):
FAULT > PARK > HOLD > NO_NEW_EPISODE > WARN > NONE. Supervisor applies a level through G5's
SupervisorMachine: HOLD and FAULT through G5's demote (FAULT goes to FAULT_LATCHED via HOLD),
PARK through CLASS_B_FAULT (Table 8b class B). It also times the policy deadline (Table 8b class
A "deadline miss > 2 ticks", G5's policy_deadline_miss_ticks; Table 8e row 4), the policy grace
(Table 8e row 7: HOLD, then FAULT_LATCHED), the HOLD bound (Table 8b, G5's hold_expired) and the
PARK move (Table 8b PARK_THEN_RELEASE with G5's park settings, PARK caps and clamp_step: AT_REST
then PARKED, TIMEOUT_10s back to HOLD; while the rest pose is TBD-measure the arm stays where
it is and the timeout returns it to HOLD) and, with a PinchLatch, the class C pinch / stall latch
(Table 8b class C, S10: the gripper opens, the arm HOLDs). No lerobot import here.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import PositiveFloat, model_validator

from kedalion.bringup.pinch import PinchLatch
from kedalion.safety.config import FrozenModel, NotMeasuredError, load_yaml
from kedalion.safety.demote import demote
from kedalion.safety.limiter import LimitsConfig, clamp_step
from kedalion.safety.liveness import LivenessConfig, Reaction
from kedalion.safety.machine import AT_REST_GUARDS, SupervisorMachine
from kedalion.safety.states import Event, Owner, Signal, State
from kedalion.safety.stop_actions import hold_expired

NS_PER_S = 1_000_000_000  # unit conversion
STATUS_BITS = 8  # Status is a one-byte register (appendix Table 2 addr 65)
STREAMING = frozenset(
    {State.TELEOP_RECORD, State.SHADOW, State.AUTONOMOUS_SUPERVISED, State.SOFT_CLAMP_WARNING}
)
TORQUE_OFF = frozenset({State.PARKED, State.IDLE, State.E_STOP_ACTIVE})  # Table 8c


class Level(StrEnum):
    NONE = "NONE"
    WARN = "WARN"
    NO_NEW_EPISODE = "NO_NEW_EPISODE"
    HOLD = "HOLD"
    PARK = "PARK"
    FAULT = "FAULT"


_RANK = {level: rank for rank, level in enumerate(Level)}


class TemperatureC(FrozenModel):
    warn: float
    no_new_episode: float
    park: float
    fault: float
    fault_clear: float
    thermal_test_offset: PositiveFloat


class VoltageRaw(FrozenModel):
    ready_min: int
    ready_max: int
    hold_below: int
    park_below: int
    park_above: int


class StatusBits(FrozenModel):
    fault: tuple[int, ...]
    park: tuple[int, ...]


class SupervisorConfig(FrozenModel):
    schema_version: Literal[1]
    policy_grace_s: PositiveFloat
    temperature_c: TemperatureC
    voltage_raw: VoltageRaw
    status_bits: StatusBits

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        t, v = self.temperature_c, self.voltage_raw
        if not (t.park < t.fault and t.fault_clear < t.fault):
            raise ValueError("temperature_c needs park < fault and fault_clear < fault")
        if not v.park_below < v.hold_below <= v.ready_min <= v.ready_max < v.park_above:
            raise ValueError("voltage_raw bands are out of order")
        return self

    @classmethod
    def from_yaml(cls, path: Path) -> SupervisorConfig:
        return cls.model_validate(load_yaml(path))

    def thermal_test(self, ambient_c: float) -> SupervisorConfig:
        """Table 8e row 9 test config: the PARK threshold lowered to ambient + the offset."""
        t = self.temperature_c
        park = ambient_c + t.thermal_test_offset
        if park >= t.park:  # Table 8e row 9 lowers the PARK threshold; never heat a servo to test
            raise ValueError(f"test PARK threshold {park} C is not below the {t.park} C PARK")
        lowered = {
            **t.model_dump(),
            "warn": min(t.warn, park),
            "no_new_episode": min(t.no_new_episode, park),
            "park": park,
        }
        return self.model_validate({**self.model_dump(), "temperature_c": lowered})


def _values(reading: Any) -> Mapping[str, int] | None:
    return reading if isinstance(reading, Mapping) else None


def _temperature_level(raw: float, t: TemperatureC) -> Level:
    for level, limit in (
        (Level.FAULT, t.fault),
        (Level.PARK, t.park),
        (Level.NO_NEW_EPISODE, t.no_new_episode),
        (Level.WARN, t.warn),
    ):
        if raw >= limit:
            return level
    return Level.NONE


def _voltage_level(raw: int, v: VoltageRaw) -> Level:
    if raw < v.park_below or raw > v.park_above:
        return Level.PARK
    return Level.HOLD if raw < v.hold_below else Level.NONE


def telemetry_level(
    telemetry: Mapping[str, Any] | None, status: Any, cfg: SupervisorConfig
) -> tuple[Level, list[str]]:
    """Strongest level of one tick and its reasons ("<Signal>:<arm>/<motor>=<raw>")."""
    found: list[tuple[Level, str]] = []
    for motor, value in sorted((_values(status) or {}).items()):
        bits = {bit for bit in range(STATUS_BITS) if int(value) >> bit & 1}
        if bits & set(cfg.status_bits.fault):
            found.append((Level.FAULT, f"{Signal.STATUS_BIT}:{motor}={value}"))
        elif bits & set(cfg.status_bits.park):
            found.append((Level.PARK, f"{Signal.STATUS_BIT}:{motor}={value}"))
        elif bits:
            found.append((Level.HOLD, f"{Signal.STATUS_BIT}:{motor}={value}"))
    t, v = cfg.temperature_c, cfg.voltage_raw
    for register, reading in sorted((telemetry or {}).items()):
        values = _values(reading)
        if values is None:
            found.append((Level.HOLD, f"{Signal.READ_FAIL}:{register}"))
            continue
        for motor, raw in sorted(values.items()):
            if register == "Present_Temperature":
                level, signal = _temperature_level(raw, t), Signal.TEMP_HI
            elif register == "Present_Voltage":
                level, signal = _voltage_level(raw, v), Signal.VOLT_OUT_OF_BAND
            else:
                continue
            if level is not Level.NONE:
                found.append((level, f"{signal}:{motor}={raw}"))
    level = max((lvl for lvl, _ in found), key=_RANK.__getitem__, default=Level.NONE)
    return level, [reason for lvl, reason in found if lvl is level]


def ready_voltage(telemetry: Mapping[str, Any] | None, cfg: SupervisorConfig) -> bool:
    """READY guard supply_voltage_in_band (Table 8a S14: followers 114-126)."""
    values = _values((telemetry or {}).get("Present_Voltage"))
    v = cfg.voltage_raw
    return bool(values) and all(v.ready_min <= raw <= v.ready_max for raw in values.values())


def fault_cleared(telemetry: Mapping[str, Any] | None, cfg: SupervisorConfig) -> bool:
    """Table 8a S8: a thermal FAULT_LATCHED clears only at <= fault_clear on every motor."""
    values = _values((telemetry or {}).get("Present_Temperature"))
    return bool(values) and max(values.values()) <= cfg.temperature_c.fault_clear


def _arm_motor(key: str) -> tuple[str, str]:
    side, motor = key.removesuffix(".pos").split("_", 1)
    if side not in ("left", "right"):
        raise ValueError(
            f"{key}: expected a BiSOFollower key left_<motor>.pos or right_<motor>.pos"
        )
    return f"follower_{side}", motor


class Supervisor:
    """One session's supervisor: the machine is the only state; GuardedRobot asks it each tick."""

    def __init__(
        self,
        machine: SupervisorMachine,
        cfg: SupervisorConfig,
        limits: LimitsConfig,
        liveness: LivenessConfig,
        pinch: PinchLatch | None = None,
    ) -> None:
        self.machine, self.cfg, self.limits, self.liveness = machine, cfg, limits, liveness
        self.pinch = pinch  # Table 8b class C latch; None: not polled
        self.slot_ns = NS_PER_S // liveness.loop_hz
        self.telemetry: Mapping[str, Any] | None = None
        self.reactions: list[dict[str, Any]] = []
        self._hold_ticks = self._park_ticks = self._still_ticks = 0
        self._previous: dict[str, float] | None = None
        self._seen = machine.state

    @property
    def state(self) -> State:
        return self.machine.state

    def begin_tick(self) -> State:
        """The state for this tick; HOLD and PARK counters restart whenever the state changed."""
        if self.machine.state is not self._seen:
            self._seen = self.machine.state
            self._hold_ticks = self._park_ticks = self._still_ticks = 0
            self._previous = None
        return self._seen

    def react(self, level: Level, reason: str, tick: int) -> None:
        """Apply a level through the machine; a level with no edge from the state is a no-op."""
        before = self.machine.state
        if level in (Level.HOLD, Level.FAULT):
            demote(self.machine, Reaction(level.value), [reason])
        elif level is Level.PARK and self.machine.can_fire(Event.CLASS_B_FAULT):
            self.machine.fire(
                Event.CLASS_B_FAULT, Owner.SUPERVISOR, reason_code=reason, reaction_class="B"
            )
        if self.machine.state is not before:
            self.reactions.append(
                {"tick": tick, "level": str(level), "reason": reason, "state": str(self.state)}
            )

    def cut(self, reason: str, tick: int) -> None:
        """Table 8b CUT: servo power was removed in hardware; the software only observes it and
        latches E_STOP_ACTIVE (a hardware-owned event, Table 8c; reaction class D)."""
        if self.machine.state is State.E_STOP_ACTIVE:
            return
        self.machine.fire(
            Event.ESTOP_PRESSED, Owner.HARDWARE, reason_code=reason, reaction_class="D"
        )
        self.reactions.append(
            {
                "tick": tick,
                "level": "CUT",
                "reason": f"ESTOP_PRESSED:{reason}",
                "state": str(self.state),
            }
        )

    def observe(self, raw_tick: Mapping[str, Any], tick: int) -> tuple[Level, list[str]]:
        """Telemetry and Status of one sidecar tick; HOLD and stronger go to the machine."""
        if raw_tick.get("telemetry") is not None:
            self.telemetry = raw_tick["telemetry"]
        # The reply error byte uses the same configured bit reactions as register 65,
        # but is observed every tick without a second bus transaction (Table 6).
        status = dict(_values(raw_tick.get("status_byte")) or {})
        for motor, error in (raw_tick.get("packet_error") or {}).items():
            status[motor] = int(status.get(motor, 0)) | int(error)
        level, reasons = telemetry_level(raw_tick.get("telemetry"), status, self.cfg)
        if _RANK[level] >= _RANK[Level.HOLD]:
            self.react(level, ";".join(reasons), tick)
        return level, reasons

    def pinch_check(
        self, raw_tick: Mapping[str, Any], goal: Mapping[str, float], tick: int
    ) -> dict[str, float]:
        """Table 8b class C: gripper targets that open a latched pinch; the arm HOLDs through
        the machine's HOLD edge, recorded with reaction class C (Table 8a S10)."""
        if self.pinch is None or raw_tick.get("telemetry") is None:
            return {}
        present = raw_tick.get("q_follower") or {}
        opened = self.pinch.observe(raw_tick["t_loop_start"], raw_tick["telemetry"], goal, present)
        for key in opened:
            reason = f"{Signal.CURRENT_HI}:{key} pinch"
            for event in (Event.FAULT, Event.CLASS_A_FAULT):  # the HOLD edge of the state
                if self.machine.can_fire(event):
                    self.machine.fire(
                        event, Owner.SUPERVISOR, reason_code=reason, reaction_class="C"
                    )
                    self.reactions.append(
                        {"tick": tick, "level": "HOLD", "reason": reason, "state": str(self.state)}
                    )
                    break
        return opened

    def episode_start_refusal(self, telemetry: Mapping[str, Any] | None = None) -> str | None:
        """Table 8a S8: no new episode at or above no_new_episode on any follower motor, judged
        on `telemetry` (a reading taken outside the loop) or else the last in-loop reading."""
        reading = telemetry if telemetry is not None else self.telemetry
        values = _values((reading or {}).get("Present_Temperature"))
        if not values:
            return "no Present_Temperature reading yet (Table 8a S8 telemetry)"
        hottest = max(values, key=values.__getitem__)
        if values[hottest] >= self.cfg.temperature_c.no_new_episode:
            return f"{Signal.TEMP_HI}:{hottest}={values[hottest]} (no new episode, Table 8a S8)"
        return None

    def deadline(self, t_fresh_ns: int, now_ns: int, tick: int, *, fresh: bool) -> None:
        """Table 8b class A deadline miss, then the Table 8e row 7 grace, since the last action.
        Missed ticks are the slots since the last fresh action without one (this tick counts
        when it brings no fresh action)."""
        elapsed = now_ns - t_fresh_ns
        missed = elapsed // self.slot_ns - (1 if fresh else 0)
        if elapsed >= self.cfg.policy_grace_s * NS_PER_S:
            self.react(Level.FAULT, f"{Signal.HEARTBEAT_LOST}:policy elapsed_ns={elapsed}", tick)
        elif missed > self.liveness.policy_deadline_miss_ticks:
            self.react(Level.HOLD, f"{Signal.DEADLINE_MISS}:policy missed={missed}", tick)

    def hold_tick(self, tick: int) -> None:
        """Table 8b HOLD is time-bounded: after hold.max_s the supervisor fires T_HOLD_60s."""
        if self.state is not State.HOLD:
            return
        self._hold_ticks += 1
        if hold_expired(self._hold_ticks, self.limits):
            self.machine.fire(Event.T_HOLD_60S, Owner.SUPERVISOR, reason_code="HOLD bound")
            self.reactions.append(
                {"tick": tick, "level": "PARK", "reason": "T_HOLD_60s", "state": str(self.state)}
            )

    def park_step(
        self, last_sent: Mapping[str, float], present: Mapping[str, float], tick: int
    ) -> dict[str, float]:
        """One PARKING tick in LeRobot units; returns the target to send."""
        park = self.limits.park
        self._park_ticks += 1
        target = dict(last_sent)
        try:
            arms = {key: _arm_motor(key) for key in last_sent}
            rest = {key: park.rest_for(arm, [motor])[motor] for key, (arm, motor) in arms.items()}
            if self.pinch is not None:  # Table 8b class C, S10: a latched gripper stays open
                rest |= {key: float(last_sent[key]) for key in self.pinch.latched if key in rest}
            tolerance = {key: park.tolerance(motor) for key, (_, motor) in arms.items()}
            still_step = {key: park.still_step(motor) for key, (_, motor) in arms.items()}
        except NotMeasuredError as error:
            reason = f"PARK_UNMEASURED:{error}"
        else:
            at_rest = all(abs(present[k] - rest[k]) <= tolerance[k] for k in rest)
            still = self._previous is not None and all(
                abs(present[k] - self._previous[k]) <= still_step[k] for k in rest
            )
            self._previous = {k: float(present[k]) for k in rest}
            self._still_ticks = self._still_ticks + 1 if at_rest and still else 0
            if self._still_ticks >= self.limits.ticks(park.still_s):
                guards = dict.fromkeys(AT_REST_GUARDS, True)
                self.machine.fire(Event.AT_REST, Owner.SUPERVISOR, guards, reason_code="at rest")
                self.reactions.append(
                    {"tick": tick, "level": "PARK", "reason": "AT_REST", "state": str(self.state)}
                )
                return target
            reason = "PARK_TIMEOUT"
            caps = self.limits.caps_for(State.PARKING, rest)
            target, _ = clamp_step(dict(last_sent), rest, caps)
        if self._park_ticks >= self.limits.ticks(park.timeout_s):
            self.machine.fire(Event.TIMEOUT_10S, Owner.SUPERVISOR, reason_code=reason)
            self.reactions.append(
                {"tick": tick, "level": "HOLD", "reason": reason, "state": str(self.state)}
            )
            return dict(last_sent)
        return target


START_EVENTS = {
    State.TELEOP_RECORD: (Event.START_TELEOP,),
    State.SHADOW: (Event.START_SHADOW,),
    State.AUTONOMOUS_SUPERVISED: (Event.ARM_AUTO, Event.START_AUTO),
}


def open_session(machine: SupervisorMachine, start: State, guards: Mapping[str, bool]) -> None:
    """IDLE -> ARM [READY guards] -> READY -> the operator's start events (Table 8c, 8d)."""
    machine.fire(Event.ARM, Owner.OPERATOR, guards)
    for event in START_EVENTS[start]:
        machine.fire(event, Owner.OPERATOR, guards)


def resume_session(machine: SupervisorMachine, start: State, guards: Mapping[str, bool]) -> None:
    """HOLD or FAULT_LATCHED -> ACK [READY guards, fault cleared] -> READY -> start events."""
    machine.fire(Event.ACK, Owner.OPERATOR, guards)
    for event in START_EVENTS[start]:
        machine.fire(event, Owner.OPERATOR, guards)
