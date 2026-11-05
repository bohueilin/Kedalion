"""Host-side liveness monitor: bus, loop deadline, camera age, policy deadline (Table 5).

observe() is called once per supervisor tick and returns the strongest reaction:
FAULT > HOLD > SKIP_INFERENCE > NONE. It never promotes state; demote() applies it.
"""

import math
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, PositiveFloat, PositiveInt, model_validator

from kedalion.safety.config import FrozenModel, load_yaml
from kedalion.safety.states import Signal


class Reaction(StrEnum):
    NONE = "NONE"
    SKIP_INFERENCE = "SKIP_INFERENCE"
    HOLD = "HOLD"
    FAULT = "FAULT"


_RANK = {
    Reaction.NONE: 0,
    Reaction.SKIP_INFERENCE: 1,
    Reaction.HOLD: 2,
    Reaction.FAULT: 3,
}


class LivenessConfig(FrozenModel):
    schema_version: Literal[1]
    loop_hz: PositiveInt
    serial_timeout_floor_s: PositiveFloat
    serial_timeout_p999_factor: PositiveFloat
    motor_absent_hold_ticks: PositiveInt
    motor_absent_fault_ticks: PositiveInt
    overrun_window_s: PositiveFloat
    overrun_max_fraction: float = Field(gt=0.0, lt=1.0)
    overrun_consecutive_hold: PositiveInt
    camera_skip_inference_s: PositiveFloat
    camera_hold_s: PositiveFloat
    camera_fault_s: PositiveFloat
    policy_deadline_miss_ticks: PositiveInt

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if not self.camera_skip_inference_s < self.camera_hold_s < self.camera_fault_s:
            raise ValueError("camera thresholds must satisfy skip < hold < fault")
        if not self.motor_absent_hold_ticks < self.motor_absent_fault_ticks:
            raise ValueError("motor_absent_hold_ticks must be < motor_absent_fault_ticks")
        return self

    @classmethod
    def from_yaml(cls, path: Path) -> "LivenessConfig":
        return cls.model_validate(load_yaml(path))


def serial_timeout_s(cfg: LivenessConfig, healthy_p999_s: float) -> float:
    """Table 5: max(floor, factor x the measured healthy p99.9 bus round trip)."""
    return max(cfg.serial_timeout_floor_s, cfg.serial_timeout_p999_factor * healthy_p999_s)


@dataclass(frozen=True)
class LivenessTick:
    motors_absent: frozenset[str] = frozenset()
    overrun: bool = False
    camera_age_s: Mapping[str, float] = field(default_factory=dict)
    policy_stall_ticks: int = 0


class LivenessMonitor:
    def __init__(self, cfg: LivenessConfig) -> None:
        self._cfg = cfg
        self._absent: dict[str, int] = {}
        self._overruns: deque[bool] = deque(maxlen=round(cfg.overrun_window_s * cfg.loop_hz))
        self._overrun_run = 0
        self.reasons: tuple[str, ...] = ()

    def observe(self, tick: LivenessTick) -> Reaction:
        cfg = self._cfg
        found: list[tuple[Reaction, str]] = []
        self._absent = {m: self._absent.get(m, 0) + 1 for m in tick.motors_absent}
        for motor, count in sorted(self._absent.items()):
            if count >= cfg.motor_absent_fault_ticks:
                found.append((Reaction.FAULT, f"{Signal.READ_FAIL}:{motor}"))
            elif count >= cfg.motor_absent_hold_ticks:
                found.append((Reaction.HOLD, f"{Signal.READ_FAIL}:{motor}"))
        self._overruns.append(tick.overrun)
        self._overrun_run = self._overrun_run + 1 if tick.overrun else 0
        too_many = sum(self._overruns) > cfg.overrun_max_fraction * self._overruns.maxlen
        if self._overrun_run >= cfg.overrun_consecutive_hold or too_many:
            found.append((Reaction.HOLD, f"{Signal.DEADLINE_MISS}:slot_overruns"))
        for camera, age in sorted(tick.camera_age_s.items()):
            if not math.isfinite(age) or age > cfg.camera_fault_s:
                found.append((Reaction.FAULT, f"{Signal.FRAME_STALE}:{camera}"))
            elif age > cfg.camera_hold_s:
                found.append((Reaction.HOLD, f"{Signal.FRAME_STALE}:{camera}"))
            elif age >= cfg.camera_skip_inference_s:
                found.append((Reaction.SKIP_INFERENCE, f"{Signal.FRAME_STALE}:{camera}"))
        if tick.policy_stall_ticks > cfg.policy_deadline_miss_ticks:
            found.append((Reaction.HOLD, f"{Signal.DEADLINE_MISS}:policy"))
        reaction = max((r for r, _ in found), key=_RANK.__getitem__, default=Reaction.NONE)
        self.reasons = tuple(reason for r, reason in found if r is reaction)
        return reaction
