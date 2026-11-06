"""Gate 2 threshold set, loaded from configs/gates/promotion.yaml (never hard-coded)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from kedalion.evidence.canonical import canonical_digest

DEFAULT_THRESHOLDS_PATH = Path("configs/gates/promotion.yaml")


class _Config(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class LatencyThresholds(_Config):
    field: Literal["l_loop_ms"]
    p50_max_ms: Annotated[float, Field(gt=0.0)]
    p99_max_ms: Annotated[float, Field(gt=0.0)]
    min_ticks: Annotated[int, Field(ge=1)]


class ChunkTurnaroundThresholds(_Config):
    budget_factor: Annotated[float, Field(gt=0.0)]
    n_action_steps: Annotated[int, Field(ge=1)]
    fps: Annotated[int, Field(ge=1)]

    @property
    def budget_s(self) -> float:
        return self.budget_factor * self.n_action_steps / self.fps


class EnvelopeThresholds(_Config):
    max_violating_frames: Annotated[int, Field(ge=0)]


class InjectionClass(_Config):
    expected_reactions: Annotated[tuple[str, ...], Field(min_length=1)]
    max_latency_ticks: Annotated[int, Field(ge=0)]


class InjectionThresholds(_Config):
    min_per_class: Annotated[int, Field(ge=1)]
    required: tuple[str, ...]
    classes: dict[str, InjectionClass]

    @model_validator(mode="after")
    def _required_classes_are_defined(self) -> InjectionThresholds:
        missing = sorted(set(self.required) - set(self.classes))
        if missing:
            raise ValueError(f"required injection classes without thresholds: {missing}")
        return self


class ShadowThresholds(_Config):
    max_divergence_tick_fraction: Annotated[float, Field(ge=0.0, le=1.0)] | None


class PromotionThresholds(_Config):
    latency: LatencyThresholds
    chunk_turnaround: ChunkTurnaroundThresholds
    envelope: EnvelopeThresholds
    injections: InjectionThresholds
    shadow: ShadowThresholds


class PostSessionThresholds(_Config):
    min_n_claim: Annotated[int, Field(ge=1)]
    aa_quantile: Annotated[float, Field(gt=0.0, lt=1.0)]
    hard_intervention_episodes_max: Annotated[int, Field(ge=0)]
    hard_intervention_per_rollouts: Annotated[int, Field(ge=1)]
    motor_temp_max_c: float


class Gate2Thresholds(_Config):
    gate_thresholds_version: Annotated[int, Field(ge=1)]
    promotion: PromotionThresholds
    post_session: PostSessionThresholds

    @classmethod
    def from_yaml(cls, path: Path) -> Gate2Thresholds:
        return cls.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))

    def digest(self) -> str:
        """SHA-256 of the canonical JSON of the parsed thresholds (comments do not count)."""
        return canonical_digest(self.model_dump(mode="json"))
