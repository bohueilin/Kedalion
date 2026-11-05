"""Gate 2 promotion verdict: "within envelope and latency budget", never task competence.

A pure function of stored bytes (Table 8d guard 1). It reads four files:
promotion.json (PromotionHeader), ticks.jsonl (TickRecord per supervisor tick),
envelope.jsonl (EnvelopeFrame per replayed frame) and injections.jsonl (InjectionRecord per
injected fault). INVALID_EVIDENCE on a digest, sidecar or threshold-version mismatch; NOT_PROVEN on
any envelope, latency or watchdog failure; SHADOW divergence caps the verdict at CONDITIONAL.
"""

from __future__ import annotations

from collections import Counter
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.experiments.spec import Sha256
from kedalion.gates.gate2_thresholds import (
    EnvelopeThresholds,
    LatencyThresholds,
)
from kedalion.gates.verdicts import Finding, Severity
from kedalion.stats import percentile_nearest_rank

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


def _latency(
    ticks: list[TickRecord], limits: LatencyThresholds, out: dict[str, Any]
) -> list[Finding]:
    values = [row.l_loop_ms for row in ticks]
    out["ticks"] = len(values)
    findings = []
    if len(values) < limits.min_ticks:
        findings.append(
            _hard(
                "latency.sample_size",
                f"{len(values)} ticks < {limits.min_ticks} required",
            )
        )
    if not values:
        return findings
    p50 = percentile_nearest_rank(values, 0.50)
    p99 = percentile_nearest_rank(values, 0.99)
    out["l_loop_p50_ms"], out["l_loop_p99_ms"] = p50, p99
    if p50 > limits.p50_max_ms:
        findings.append(_hard("latency.p50", f"L_loop p50 {p50} ms > {limits.p50_max_ms} ms"))
    if p99 > limits.p99_max_ms:
        findings.append(_hard("latency.p99", f"L_loop p99 {p99} ms > {limits.p99_max_ms} ms"))
    return findings


def _envelope(
    frames: list[EnvelopeFrame], limits: EnvelopeThresholds, out: dict[str, Any]
) -> list[Finding]:
    violating = [frame for frame in frames if frame.violations]
    by_reason = dict(sorted(Counter(r for frame in violating for r in frame.violations).items()))
    out["envelope_frames"] = len(frames)
    out["envelope_violating_frames"] = len(violating)
    out["envelope_violations_by_reason"] = by_reason
    if not frames:
        return [_hard("envelope.sample_size", "envelope.jsonl holds no replayed frames")]
    if len(violating) > limits.max_violating_frames:
        return [
            _hard(
                "envelope.violations",
                f"{len(violating)} of {len(frames)} frames outside the envelope: {by_reason}",
            )
        ]
    return []
