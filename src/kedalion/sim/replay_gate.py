"""Deterministic replay gate over a recorded joint series (appendix Table 9, Deliverable 1).

mj_forward only, no stochastic component, seeds not applicable; every report is sim-only.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, ConfigDict, model_validator

from kedalion.sim.model import (
    GRIPPER_FULL_SCALE,
    MOTORS,
    JointMapping,
    TbdFloat,
    load_config_section,
)

# Table 1.11 "0.088 deg (360 deg/4095)"; LeRobot's DEGREES normalization divides by 4095.
TICKS_PER_TURN = 4095


def limits_from_calibration(
    calibration: Mapping[str, Mapping[str, int]], prefix: str = ""
) -> dict[str, tuple[float, float]]:
    """LeRobot calibration JSON -> per-key range in LeRobot units.

    Body joints: DEGREES = (raw - mid) * 360 / 4095, mid = (range_min + range_max) / 2
    (lerobot v0.6.1 motors_bus.py, _normalize). Gripper: linear 0-100 (Table 9).
    """
    limits: dict[str, tuple[float, float]] = {}
    for motor in MOTORS:
        lo, hi = int(calibration[motor]["range_min"]), int(calibration[motor]["range_max"])
        if hi <= lo:
            raise ValueError(f"{prefix}{motor}: range_max {hi} <= range_min {lo}")
        if motor == "gripper":
            limits[f"{prefix}{motor}.pos"] = (0.0, GRIPPER_FULL_SCALE)
        else:
            half = (hi - lo) / 2.0 * 360.0 / TICKS_PER_TURN
            limits[f"{prefix}{motor}.pos"] = (-half, half)
    return limits


class ReplaySettings(BaseModel):
    """The `replay:` section of configs/sim/cage.yaml."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    rated_torque_nm: float
    torque_joints: tuple[str, ...]
    grasp_site: str
    payload_kg: TbdFloat

    @classmethod
    def from_yaml(cls, path: str | Path) -> ReplaySettings:
        return cls.model_validate(load_config_section(path, "replay"))


class ReplayLimits(BaseModel):
    """Everything a frame is compared against, apart from the cage thresholds."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    joint_mapping: JointMapping
    calib_range: dict[str, tuple[float, float]]
    rated_torque_nm: float
    torque_joints: tuple[str, ...]
    grasp_site: str
    payload_kg: float

    @model_validator(mode="after")
    def _keys_match(self) -> ReplayLimits:
        expected = set(self.joint_mapping.lerobot_keys())
        if set(self.calib_range) != expected:
            raise ValueError(f"calib_range keys {sorted(self.calib_range)} != {sorted(expected)}")
        return self
