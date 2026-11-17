"""Preregistered ExperimentSpec (appendix Table 7c), frozen before any rollout.

Mechanism copied by specification from Hermes@5c44823 src/hermes/fleet/contracts.py:148-221
(frozen strict model whose identity is the SHA-256 of its canonical JSON); the fields follow
appendix Table 7c, not FleetLab's scenario fields.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from kedalion.evidence.canonical import (
    canonical_digest,
    canonical_json_bytes,
    sha256_hex,
)

Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
UtcTimestamp = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?Z$")]
Identifier = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")]  # Hermes contracts.py:155
IcId = Annotated[str, Field(pattern=r"^[A-Za-z0-9_.-]{1,64}$")]
ConditionName = Literal["ID", "OOD-L", "OOD-P", "OOD-D"]  # Table 7a conditions

#: Carried verbatim on every surface (design section 4.8 item 5). Import it; never retype it.
REQUIRED_LABELS: tuple[str, ...] = (
    "HW_LAB_SUPERVISED",
    "NOT_A_SAFETY_CLAIM",
    "NO_DEPLOYMENT_AUTHORITY",
    "NOT_CALIBRATED_TO_ANY_PRODUCTION_SYSTEM",
    "SUCCESS_RATE_CARRIES_DENOMINATOR",
)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)


class ConditionPlan(_Strict):
    """One condition block and its frozen rollout schedule over initial-condition (IC) ids."""

    name: ConditionName
    schedule: Annotated[tuple[IcId, ...], Field(min_length=1)]


class SeedPlan(_Strict):
    """Table 7c seed set: IC order, alias assignment, training seeds."""

    ic_order_seed: int
    alias_seed: int
    training_seeds: Annotated[tuple[int, ...], Field(min_length=1)]


class ExperimentSpec(_Strict):
    """One preregistered hardware evaluation block; its digest binds every later artifact."""

    schema_id: Literal["kedalion.experiment-spec.v1"] = "kedalion.experiment-spec.v1"
    experiment_id: Identifier
    decision_owner: Annotated[str, Field(min_length=1, max_length=64)]
    question: Annotated[str, Field(min_length=1, max_length=300)]
    task: Identifier
    scope: Literal["HW_LAB_SUPERVISED"] = "HW_LAB_SUPERVISED"
    #: Exactly one axis per block (Table 7c): a policy, a condition, or the A/A alias pair.
    variation_axis: Annotated[
        str, Field(pattern=r"^(policy|condition|alias):[A-Za-z0-9_.-]{1,64}$")
    ]
    primary_condition: ConditionName = "ID"
    conditions: Annotated[tuple[ConditionPlan, ...], Field(min_length=1)]
    primary_estimand: Literal["success_k_of_n_wilson95"] = "success_k_of_n_wilson95"
    #: Decision rule: the primary condition must reach at least this many counted successes.
    success_k_min: Annotated[int, Field(ge=1)]
    checkpoint_digest: Sha256
    checkpoint_rule: Annotated[str, Field(min_length=1, max_length=300)]
    calibration_hash: Sha256
    median_demo_s: Annotated[float, Field(gt=0.0)]
    #: Table 7c: timeout = 3-5 x the median demonstration duration.
    timeout_factor: Annotated[float, Field(ge=3.0, le=5.0)]
    seeds: SeedPlan
    ic_template_digest: Sha256
    rubric_sha256: Sha256
    stopping_rule: Literal["fixed_n"] = "fixed_n"
    power_statement: Annotated[str, Field(min_length=1, max_length=600)]
    aa_floor_id: Identifier
    #: F-06: the owner's intended A/A extent, the IC ids each alias runs exactly once. Optional
    #: and omitted from the bytes when absent, so earlier v1 specs keep their digests.
    aa_schedule: Annotated[tuple[IcId, ...], Field(min_length=1)] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    blinding_statement: Annotated[str, Field(min_length=1, max_length=600)]
    gate_thresholds_digest: Sha256
    #: Author-declared; the git commit that adds experiments/<id>.json is the external witness.
    frozen_at_utc: UtcTimestamp
    labels: tuple[str, ...] = REQUIRED_LABELS

    @model_validator(mode="after")
    def _check_structure(self) -> ExperimentSpec:
        names = [plan.name for plan in self.conditions]
        if len(set(names)) != len(names):
            raise ValueError("conditions: each condition appears once (never pooled; Table 7c)")
        if self.primary_condition not in names:
            raise ValueError(f"primary_condition {self.primary_condition} has no schedule")
        n_primary = len(self.condition(self.primary_condition).schedule)
        if self.success_k_min > n_primary:
            raise ValueError(f"success_k_min {self.success_k_min} exceeds n = {n_primary}")
        if self.aa_schedule is not None and len(set(self.aa_schedule)) != len(self.aa_schedule):
            raise ValueError("aa_schedule: each A/A IC appears once (run once under each alias)")
        if self.labels != REQUIRED_LABELS:
            raise ValueError("labels must equal REQUIRED_LABELS verbatim")
        return self

    def condition(self, name: str) -> ConditionPlan:
        for plan in self.conditions:
            if plan.name == name:
                return plan
        raise KeyError(name)

    @property
    def timeout_s(self) -> float:
        return self.timeout_factor * self.median_demo_s

    @property
    def n_training_seeds(self) -> int:
        return len(self.seeds.training_seeds)

    def digest(self) -> str:
        return canonical_digest(self.model_dump(mode="json"))


class FrozenSpecMismatch(Exception):
    """A frozen preregistration file is absent or differs from the spec being checked."""


def spec_file_bytes(spec: ExperimentSpec) -> bytes:
    """Canonical JSON plus LF (design 3.9 framing). The digest covers the bytes without the LF."""
    return canonical_json_bytes(spec.model_dump(mode="json")) + b"\n"


def freeze(spec: ExperimentSpec, path: Path) -> str:
    """Write the spec once (append-only) and return its digest; identical re-freezes are no-ops."""
    path = Path(path)
    payload = spec_file_bytes(spec)
    if path.exists():
        if path.read_bytes() != payload:
            raise FrozenSpecMismatch(
                f"{path.name} already holds a different spec; preregistrations are append-only"
            )
        return spec.digest()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(payload)
    return spec.digest()


def check_frozen(spec: ExperimentSpec, path: Path) -> str:
    """Return the spec digest if `path` holds exactly its frozen bytes, else raise."""
    path = Path(path)
    if not path.is_file():
        raise FrozenSpecMismatch(f"not frozen: {path.name} does not exist")
    stored = path.read_bytes()
    if stored != spec_file_bytes(spec):
        raise FrozenSpecMismatch(
            f"spec digest {spec.digest()} differs from frozen file {path.name} "
            f"(stored bytes sha256 {sha256_hex(stored)})"
        )
    return spec.digest()


def load_spec(path: Path) -> ExperimentSpec:
    """Parse and validate a spec from JSON bytes (any key order or whitespace)."""
    return ExperimentSpec.model_validate_json(Path(path).read_bytes())
