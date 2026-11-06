"""Per-motor slew limiter and the configs/safety/limits.yaml schema.

The cap applies to the step from the last SENT target (design 3.10 S6, Table 8a S6).
LeRobot's own max_relative_target clamps against the present position instead
(LeRobot v0.6.1 src/lerobot/robots/so_follower/so_follower.py:223-226); that is a
different rule and is not used.
"""

import math
from collections.abc import Iterable
from pathlib import Path
from typing import Literal

from pydantic import (
    Field,
    PositiveFloat,
    PositiveInt,
    field_validator,
    model_validator,
)

from kedalion.safety.config import FrozenModel, MaybePositive, load_yaml, measured
from kedalion.safety.states import State

MODES = ("TELEOP", "AUTONOMOUS", "PARK", "RECOVERY")
# States that stream new targets, and the cap set each uses. SHADOW is human teleop
# (Table 8c SHADOW row). States not listed send no new targets (HOLD re-sends one).
MODE_FOR_STATE = {
    State.TELEOP_RECORD: "TELEOP",
    State.SHADOW: "TELEOP",
    State.AUTONOMOUS_SUPERVISED: "AUTONOMOUS",
    State.SOFT_CLAMP_WARNING: "AUTONOMOUS",
    State.PARKING: "PARK",
    State.RECOVERY: "RECOVERY",
}


def is_gripper(motor: str) -> bool:
    return motor.removesuffix(".pos").endswith("gripper")


class ModeCaps(FrozenModel):
    arm: PositiveFloat
    gripper: PositiveFloat


class ClampMonitorConfig(FrozenModel):
    saturation_consecutive_ticks: PositiveInt
    saturation_window_s: PositiveFloat
    saturation_window_fraction: float = Field(gt=0.0, lt=1.0)
    warning_clamped_ticks_in_window: PositiveInt | Literal["TBD-measure"]


class HoldConfig(FrozenModel):
    max_s: PositiveFloat


class ParkConfig(FrozenModel):
    rest_tolerance_arm_deg: PositiveFloat
    rest_tolerance_gripper: MaybePositive
    still_s: PositiveFloat
    still_max_step_arm_deg: MaybePositive
    still_max_step_gripper: MaybePositive
    timeout_s: PositiveFloat
    rest_pose: dict[str, dict[str, float | Literal["TBD-measure"]]]

    def rest_for(self, arm: str, motors: Iterable[str]) -> dict[str, float]:
        pose = self.rest_pose[arm]
        return {m: measured(pose[m], f"park.rest_pose.{arm}.{m}") for m in motors}

    def tolerance(self, motor: str) -> float:
        if is_gripper(motor):
            return measured(self.rest_tolerance_gripper, "park.rest_tolerance_gripper")
        return self.rest_tolerance_arm_deg

    def still_step(self, motor: str) -> float:
        if is_gripper(motor):
            return measured(self.still_max_step_gripper, "park.still_max_step_gripper")
        return measured(self.still_max_step_arm_deg, "park.still_max_step_arm_deg")


class LimitsConfig(FrozenModel):
    schema_version: Literal[1]
    loop_hz: PositiveInt
    modes: dict[str, ModeCaps]
    measured_caps: dict[str, dict[str, PositiveFloat]] | Literal["TBD-measure"] = "TBD-measure"
    tracking_error: dict[str, PositiveFloat] | Literal["TBD-measure"] = "TBD-measure"
    commissioning_keypoint_m_s: PositiveFloat
    clamp_monitor: ClampMonitorConfig
    hold: HoldConfig
    park: ParkConfig
    config_version: str = Field(min_length=1)  # bumped by every freeze (plan Task 7.38)

    @field_validator("modes")
    @classmethod
    def _all_modes(cls, value: dict[str, ModeCaps]) -> dict[str, ModeCaps]:
        if set(value) != set(MODES):
            raise ValueError(f"modes must be exactly {MODES}")
        return value

    @model_validator(mode="after")
    def _complete_measured_maps(self):
        motors = {
            f"{arm.removeprefix('follower_')}_{m}"
            for arm, values in self.park.rest_pose.items()
            for m in values
        }
        if isinstance(self.tracking_error, dict) and set(self.tracking_error) != {
            m for m in motors if not is_gripper(m)
        }:
            raise ValueError("tracking_error needs every arm motor of both followers, no grippers")
        if isinstance(self.measured_caps, dict):
            if set(self.measured_caps) != set(MODES):
                raise ValueError("measured_caps needs every mode")
            if any(set(values) != motors for values in self.measured_caps.values()):
                raise ValueError("measured_caps needs every motor of both followers")
        return self

    @classmethod
    def from_yaml(cls, path: Path) -> "LimitsConfig":
        return cls.model_validate(load_yaml(path))

    def ticks(self, seconds: float) -> int:
        return round(seconds * self.loop_hz)

    def caps_for(
        self, state: State, motors: Iterable[str], arm: str | None = None
    ) -> dict[str, float]:
        if state not in MODE_FOR_STATE:
            raise ValueError(f"{state} streams no new targets")
        return self.caps_for_mode(MODE_FOR_STATE[state], motors, arm)

    def caps_for_mode(
        self, mode: str, motors: Iterable[str], arm: str | None = None
    ) -> dict[str, float]:
        caps = self.modes[mode]
        if self.measured_caps == "TBD-measure":
            return {m: caps.gripper if is_gripper(m) else caps.arm for m in motors}
        prefix = arm.removeprefix("follower_") + "_" if arm else ""
        return {m: self.measured_caps[mode][prefix + m.removesuffix(".pos")] for m in motors}


def clamp_step(
    last_sent: dict[str, float],
    proposed: dict[str, float],
    caps: dict[str, float],
) -> tuple[dict[str, float], set[str]]:
    """Limit each motor's step from the last sent target; return (targets, clamped motors)."""
    if not (proposed.keys() == last_sent.keys() == caps.keys()):
        raise ValueError("last_sent, proposed and caps must name the same motors")
    targets: dict[str, float] = {}
    clamped: set[str] = set()
    for motor, goal in proposed.items():
        start, cap = last_sent[motor], caps[motor]
        if not (math.isfinite(goal) and math.isfinite(start)):
            raise ValueError(f"non-finite target for {motor}")
        if not (math.isfinite(cap) and cap > 0.0):
            raise ValueError(f"cap for {motor} must be finite and > 0")
        step = goal - start
        if abs(step) > cap:
            targets[motor] = start + math.copysign(cap, step)
            clamped.add(motor)
        else:
            targets[motor] = goal
    return targets, clamped


def commissioning_step(last_sent, proposed, caps, keypoints, max_step_m):
    """Shorten the joint-limited step until every FK keypoint step meets Table 8a S6."""
    if not math.isfinite(max_step_m) or max_step_m <= 0:
        raise ValueError("commissioning keypoint step must be positive and finite")
    target, clamped = clamp_step(last_sent, proposed, caps)
    start = keypoints(last_sent)
    if not start or any(not math.isfinite(v) for point in start for v in point):
        raise ValueError("commissioning FK keypoints are absent or nonfinite")
    while True:
        end = keypoints(target)
        distances = [math.dist(a, b) for a, b in zip(start, end, strict=True)]
        if any(not math.isfinite(d) for d in distances):
            raise ValueError("commissioning FK returned nonfinite keypoints")
        if max(distances) <= max_step_m:
            break
        reduced = {k: last_sent[k] + (target[k] - last_sent[k]) / 2 for k in target}
        if reduced == target:
            target = dict(last_sent)
            break
        target = reduced
    return target, clamped | {k for k in target if target[k] != proposed[k]}
