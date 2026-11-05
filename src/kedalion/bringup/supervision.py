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

from enum import StrEnum
from pathlib import Path
from typing import Literal, Self

from pydantic import PositiveFloat, model_validator

from kedalion.safety.config import FrozenModel, load_yaml
from kedalion.safety.states import State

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
