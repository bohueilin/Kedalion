"""Typed view of configs/bringup/week0.yaml (all numbers sit in the YAML, never here)."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Storage(_Model):
    min_free_gb: float


class Camera(_Model):
    nominal_fps: int
    width: int
    height: int
    fourcc: str
    receipt_frames: int
    max_arrival_gap_factor: float
    max_mass_g: float
    min_dfov_deg: float


class Bus(_Model):
    bench_cycles: int
    two_bus_read_p99_ms_max: float


class Estop(_Model):
    max_unreadable_ms: float


class VelocityUnit(_Model):
    bus: str
    motor: str


class Soak(_Model):
    duration_s: float
    fps: int
    period_p99_ms_max: float
    overrun_fraction_max: float
    camera_age_p99_factor: float


class Week0Config(_Model):
    schema_version: int
    storage: Storage
    camera: Camera
    bus: Bus
    estop: Estop
    velocity_unit: VelocityUnit
    soak: Soak

    @classmethod
    def from_yaml(cls, path: Path = Path("configs/bringup/week0.yaml")) -> Week0Config:
        return cls.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))
