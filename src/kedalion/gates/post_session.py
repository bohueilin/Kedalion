"""Gate 2 post-session verdict over an EVAL_ROLLOUT bundle: the only evidence-ladder rung mover.

A pure function of stored bytes. It reads session.json (SessionHeader), eval_spec.json (the
frozen ExperimentSpec, canonical bytes), rollouts.jsonl (RolloutRecord per evaluation episode) and
aa_block.jsonl (AARecord per A/A rollout). Counted success follows Table 7d: intervened,
fault-terminated and timed-out episodes count as failures. Guardrails are non-compensatory
(Table 7c); a primary-condition n below min_n_claim is a pilot, not a success-rate claim (Table 7a).
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.experiments.spec import (
    ConditionName,
    IcId,
    Sha256,
    UtcTimestamp,
)
from kedalion.gates.verdicts import Finding, Severity

POST_SESSION_FILES = (
    "session.json",
    "eval_spec.json",
    "rollouts.jsonl",
    "aa_block.jsonl",
)


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)


class SessionHeader(_Record):
    kind: Literal["EVAL_ROLLOUT"]
    session_id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")]
    spec_digest: Sha256
    gate_thresholds_digest: Sha256


class RolloutRecord(_Record):
    """One evaluation episode. episode_ix, seed and success are the lerobot eval_info.json
    per-episode keys (lerobot@v0.6.1 src/lerobot/scripts/lerobot_eval.py:653-659); success is the
    graded rubric outcome before Table 7d's failure rules; the other fields are lab fields."""

    episode_ix: Annotated[int, Field(ge=0)]
    seed: int
    condition: ConditionName
    ic_id: IcId
    alias: Annotated[str, Field(min_length=1, max_length=32)]
    checkpoint_digest: Sha256
    started_at_utc: UtcTimestamp
    duration_s: Annotated[float, Field(ge=0.0)]
    success: bool
    hard_intervention: bool
    fault_terminated: bool
    max_motor_temp_c: float
    calibration_hash: Sha256


class AARecord(_Record):
    alias: Literal["AA_1", "AA_2"]
    ic_id: IcId
    checkpoint_digest: Sha256
    started_at_utc: UtcTimestamp
    success: bool


def _hard(finding_id: str, message: str) -> Finding:
    return Finding(id=finding_id, severity=Severity.ERROR, message=message)


def _utc(value: str) -> datetime:
    return datetime.fromisoformat(value)
