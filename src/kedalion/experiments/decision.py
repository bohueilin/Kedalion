"""DecisionRecord: the one-page result of a preregistered block. It never authorizes anything.

Mechanism copied by specification from Hermes@5c44823 src/hermes/fleet/contracts.py:238-276
(deployment_permission Literal["NONE"], labels carried verbatim, record digest). The Hermes
comment "outcome None whenever INVALID_EXPERIMENT" is enforced here by a validator: an
INVALID_EVIDENCE verdict carries no rate at all ("no digest, no metric").
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from kedalion.evidence.canonical import canonical_digest
from kedalion.evidence.scope import EVIDENCE_BOUNDARY
from kedalion.experiments.aa import AAFloor
from kedalion.experiments.spec import (
    REQUIRED_LABELS,
    ConditionName,
    ExperimentSpec,
    Sha256,
)
from kedalion.gates.gate2_common import Gate2Result
from kedalion.gates.verdicts import Gate2Verdict

#: Table 7a reporting rule: intervals cover evaluation sampling noise only.
SAMPLING_NOISE_LIMITATION = (
    "Wilson intervals cover evaluation sampling noise, not seed-to-seed training variance."
)
#: Table 7c checkpoint rule wording when n_training_seeds is 1.
SINGLE_SEED_LIMITATION = "single training seed"


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ConditionResult(_Frozen):
    condition: ConditionName
    role: Literal["PRIMARY", "EXPLORATORY"]
    k: Annotated[int, Field(ge=0)]
    n: Annotated[int, Field(ge=1)]
    wilson_low: float
    wilson_high: float


class DecisionRecord(_Frozen):
    schema_id: Literal["kedalion.decision-record.v1"] = "kedalion.decision-record.v1"
    experiment_id: str
    decision_owner: str
    question: str
    spec_digest: Sha256
    checkpoint_digest: Sha256
    bundle_manifest_sha256: Sha256
    aa_floor_id: str
    gate_verdict: Gate2Verdict
    driving_finding: str
    primary: ConditionResult | None
    exploratory: tuple[ConditionResult, ...]
    aa_floor: AAFloor | None
    n_training_seeds: Annotated[int, Field(ge=1)]
    scope: Literal["HW_LAB_SUPERVISED"] = "HW_LAB_SUPERVISED"
    labels: tuple[str, ...] = REQUIRED_LABELS
    deployment_permission: Literal["NONE"] = "NONE"
    limitations: Annotated[tuple[str, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def _invalid_evidence_carries_no_rate(self) -> DecisionRecord:
        if self.labels != REQUIRED_LABELS:
            raise ValueError("labels must equal REQUIRED_LABELS verbatim")
        invalid = self.gate_verdict is Gate2Verdict.INVALID_EVIDENCE
        if invalid and (self.primary is not None or self.exploratory or self.aa_floor is not None):
            raise ValueError("an INVALID_EVIDENCE record carries no rate and no A/A floor")
        if not invalid and self.primary is None:
            raise ValueError("a record with a valid verdict states its primary k/n")
        return self

    def record_digest(self) -> str:
        return canonical_digest(self.model_dump(mode="json"))


def _condition(name: str, role: str, stats: dict[str, Any]) -> ConditionResult:
    return ConditionResult.model_validate(
        {
            "condition": name,
            "role": role,
            **{key: stats[key] for key in ("k", "n", "wilson_low", "wilson_high")},
        }
    )


def build_decision_record(
    spec: ExperimentSpec, result: Gate2Result, bundle_manifest_sha256: str
) -> DecisionRecord:
    """Project a post-session Gate2Result onto the DecisionRecord for the frozen `spec`."""
    if result.gate != "post_session":
        raise ValueError("a DecisionRecord is built from a post-session result")
    limitations = [
        SAMPLING_NOISE_LIMITATION,
        spec.blinding_statement,
        EVIDENCE_BOUNDARY,
    ]
    if spec.n_training_seeds == 1:
        limitations.insert(0, SINGLE_SEED_LIMITATION)
    primary = None
    exploratory: tuple[ConditionResult, ...] = ()
    aa_floor = None
    if result.verdict is not Gate2Verdict.INVALID_EVIDENCE:
        if result.measurements["spec_digest"] != spec.digest():
            raise ValueError("the gate result belongs to a different ExperimentSpec")
        conditions = result.measurements["conditions"]
        primary = _condition(spec.primary_condition, "PRIMARY", conditions[spec.primary_condition])
        exploratory = tuple(
            _condition(name, "EXPLORATORY", stats)
            for name, stats in sorted(conditions.items())
            if name != spec.primary_condition
        )
        aa_floor = AAFloor.model_validate(result.measurements["aa_floor"])
    return DecisionRecord(
        experiment_id=spec.experiment_id,
        decision_owner=spec.decision_owner,
        question=spec.question,
        spec_digest=spec.digest(),
        checkpoint_digest=spec.checkpoint_digest,
        bundle_manifest_sha256=bundle_manifest_sha256,
        aa_floor_id=spec.aa_floor_id,
        gate_verdict=result.verdict,
        driving_finding=result.driving_finding,
        primary=primary,
        exploratory=exploratory,
        aa_floor=aa_floor,
        n_training_seeds=spec.n_training_seeds,
        limitations=tuple(limitations),
    )


def claim_sentence(record: DecisionRecord) -> str:
    """The design 3.8 claim template; refuses INVALID_EVIDENCE (no digest, no metric)."""
    if record.primary is None:
        raise ValueError("no claim sentence for INVALID_EVIDENCE: no digest, no metric")
    p = record.primary
    seeds = (
        SINGLE_SEED_LIMITATION
        if record.n_training_seeds == 1
        else f"{record.n_training_seeds} training seeds"
    )
    return (
        f"Under ExperimentSpec {record.spec_digest}, checkpoint {record.checkpoint_digest}, "
        f"{p.k}/{p.n} {p.condition} rollouts succeeded "
        f"(Wilson 95 % {100 * p.wilson_low:.1f}–{100 * p.wilson_high:.1f} %), "
        f"A/A floor {record.aa_floor_id}, {seeds}, supervised bench, {record.scope}, "
        f"deployment permission {record.deployment_permission}."
    )
