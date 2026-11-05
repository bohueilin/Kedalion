"""Gate 2 promotion verdict: "within envelope and latency budget", never task competence.

A pure function of stored bytes (Table 8d guard 1). It reads four files:
promotion.json (PromotionHeader), ticks.jsonl (TickRecord per supervisor tick),
envelope.jsonl (EnvelopeFrame per replayed frame) and injections.jsonl (InjectionRecord per
injected fault). INVALID_EVIDENCE on a digest, sidecar or threshold-version mismatch; NOT_PROVEN on
any envelope, latency or watchdog failure; SHADOW divergence caps the verdict at CONDITIONAL.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.experiments.spec import Sha256
from kedalion.gates.verdicts import Finding, Severity

PROMOTION_FILES = (
    "promotion.json",
    "ticks.jsonl",
    "envelope.jsonl",
    "injections.jsonl",
)


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)


class PromotionHeader(_Record):
    kind: Literal["PROMOTION"]
    checkpoint_digest: Sha256
    gate_thresholds_digest: Sha256


class TickRecord(_Record):
    """One supervisor tick of a SHADOW or loop-bench run; l_loop_ms is Table 7d L_loop."""

    tick: Annotated[int, Field(ge=0)]
    l_loop_ms: Annotated[float, Field(ge=0.0)]
    shadow_divergence: bool


class EnvelopeFrame(_Record):
    """One replayed frame; violations lists reasons (joint range, contact, cage, gravity torque)."""

    episode_ix: Annotated[int, Field(ge=0)]
    frame: Annotated[int, Field(ge=0)]
    violations: tuple[str, ...]


class InjectionRecord(_Record):
    """One injected fault (Table 8e); reaction_tick None means no reaction was observed."""

    injection_class: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]
    seed: int
    deadline_tick: Annotated[int, Field(ge=0)]
    reaction_tick: Annotated[int, Field(ge=0)] | None
    reaction: str | None


def _hard(finding_id: str, message: str) -> Finding:
    return Finding(id=finding_id, severity=Severity.ERROR, message=message)
