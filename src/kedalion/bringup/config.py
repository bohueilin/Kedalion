"""Typed view of configs/bringup/week0.yaml (all numbers sit in the YAML, never here)."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, model_validator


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


class CageAcceptance(_Model):
    max_residual_mm: float
    min_poses: int


class StageA(_Model):
    n_id: int
    stage_c_entry_k: int
    timeout_factor: float
    ic_count_id: int


class Shadow(_Model):
    horizons: tuple[int, ...]
    divergence_limit: float | None = None


class ChunkInference(_Model):
    budget_factor: float


class SelfTest(_Model):
    bus_loss_timeout_reads: int
    stall_ticks: tuple[int, ...]
    stall_long_s: float
    trials_per_kind: int


class PolicyFeedSettings(_Model):
    n_action_steps: int
    computation_s: float
    constraint_s: float
    switch_interval_s: float
    aggregate: Literal["weighted_average", "latest_only"]
    blend_old_weight: float
    blend_new_weight: float

    @model_validator(mode="after")
    def _convex(self) -> PolicyFeedSettings:
        weights = (self.blend_old_weight, self.blend_new_weight)
        if min(weights) < 0 or not math.isclose(sum(weights), 1.0):
            raise ValueError(f"blend weights {weights} must be >= 0 and sum to 1 (convex blend)")
        return self

    @property
    def blend(self) -> tuple[float, float] | None:
        """(old, new) weights for the overlap of two chunks; None: latest_only replaces."""
        if self.aggregate == "latest_only":
            return None
        return (self.blend_old_weight, self.blend_new_weight)


class Block1Config(_Model):
    schema_version: int
    cage_acceptance: CageAcceptance
    stage_a: StageA
    shadow: Shadow
    chunk_inference: ChunkInference
    selftest: SelfTest
    policy_feed: PolicyFeedSettings

    @classmethod
    def from_yaml(cls, path: Path = Path("configs/bringup/block1.yaml")) -> Block1Config:
        return cls.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))
