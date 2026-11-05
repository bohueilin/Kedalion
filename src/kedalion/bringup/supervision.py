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
it is and the timeout returns it to HOLD). No lerobot import here.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import PositiveFloat, model_validator

from kedalion.safety.config import FrozenModel, load_yaml
from kedalion.safety.states import Signal, State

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
