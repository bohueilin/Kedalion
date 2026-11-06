"""Gate 2: replayed SHADOW envelope, stub loop latency and SHADOW chunk turnaround.

These measurements do not establish checkpoint-dependent autonomous-loop timing or task competence.

A pure function of stored bytes (Table 8d guard 1). Its legacy format reads four files:
promotion.json (PromotionHeader), ticks.jsonl (TickRecord per supervisor tick),
envelope.jsonl (EnvelopeFrame per replayed frame) and injections.jsonl (InjectionRecord per
injected fault). Explicit-source bundles also carry chunks.jsonl with SHADOW turnaround
intervals. INVALID_EVIDENCE on a digest, sidecar or threshold-version mismatch; NOT_PROVEN on
any envelope, latency or watchdog failure; SHADOW divergence caps the verdict at CONDITIONAL.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.experiments.spec import Sha256
from kedalion.gates.gate2_common import (
    Gate2Result,
    InvalidEvidence,
    read_json,
    read_jsonl,
    run_gate,
)
from kedalion.gates.gate2_thresholds import (
    ChunkTurnaroundThresholds,
    EnvelopeThresholds,
    Gate2Thresholds,
    InjectionThresholds,
    LatencyThresholds,
    ShadowThresholds,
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
    """A tick in one source's clock; l_loop_ms is Table 7d L_loop.

    LEGACY preserves re-gating of archived source-less bundles. New hardware bundles use
    explicit sources, and may never mix those rows with the archived representation.
    """

    source: Literal["LEGACY", "SHADOW", "AUTONOMOUS_LOOP_BENCH"] = "LEGACY"
    tick: Annotated[int, Field(ge=0)]
    l_loop_ms: Annotated[float, Field(ge=0.0)]
    shadow_divergence: bool


class ChunkRecord(_Record):
    """One SHADOW prediction's off-loop interval, using the captured monotonic nanoseconds."""

    chunk: Annotated[int, Field(ge=0)]
    t_start: Annotated[int, Field(ge=0)]
    t_end: Annotated[int, Field(ge=0)]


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


def _chunk_turnaround(
    rows: list[ChunkRecord], limits: ChunkTurnaroundThresholds, out: dict[str, Any]
) -> list[Finding]:
    if [row.chunk for row in rows] != list(range(len(rows))) or any(
        row.t_end < row.t_start for row in rows
    ):
        raise InvalidEvidence(
            "chunk_turnaround.sequence", "chunk indices or timestamps are invalid"
        )
    values = [(row.t_end - row.t_start) / 1_000_000_000 for row in rows]  # ns -> seconds
    over = sum(value > limits.budget_s for value in values)
    out.update(
        chunk_turnaround_n=len(rows),
        chunk_turnaround_budget_s=limits.budget_s,
        chunk_turnaround_over_budget_n=over,
        chunk_turnaround_max_s=max(values, default=None),
    )
    if not rows:
        return [_hard("chunk_turnaround.sample_size", "no measured SHADOW chunks")]
    if over:
        return [
            _hard(
                "chunk_turnaround.budget",
                f"{over}/{len(rows)} SHADOW chunks exceed {limits.budget_s} s",
            )
        ]
    return []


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


def _injections(
    rows: list[InjectionRecord], limits: InjectionThresholds, out: dict[str, Any]
) -> list[Finding]:
    findings = []
    summary: dict[str, dict[str, int]] = {}
    present = {row.injection_class for row in rows}
    for name, rule in limits.classes.items():
        if name not in limits.required and name not in present:
            continue
        mine = [row for row in rows if row.injection_class == name]
        fired = [
            row
            for row in mine
            if row.reaction in rule.expected_reactions
            and row.reaction_tick is not None
            and row.reaction_tick - row.deadline_tick <= rule.max_latency_ticks
        ]
        summary[name] = {
            "n": len(mine),
            "fired_within_limit": len(fired),
            "max_latency_ticks": rule.max_latency_ticks,
        }
        if len(mine) < limits.min_per_class:
            findings.append(
                _hard(
                    f"injections.{name}.count",
                    f"{len(mine)} injections < {limits.min_per_class} required",
                )
            )
        if len(fired) < len(mine):
            findings.append(
                _hard(
                    f"injections.{name}.reaction",
                    f"fired in {len(fired)}/{len(mine)} injections within "
                    f"<= {rule.max_latency_ticks} ticks "
                    f"of the deadline (expected {list(rule.expected_reactions)})",
                )
            )
    out["injections"] = summary
    return findings


def _shadow(
    ticks: list[TickRecord], limits: ShadowThresholds, out: dict[str, Any]
) -> list[Finding]:
    diverged = sum(1 for row in ticks if row.shadow_divergence)
    out["shadow_divergence_ticks"] = diverged
    if diverged == 0:
        return []
    cap = limits.max_divergence_tick_fraction
    if cap is None:
        message = (
            f"{diverged} divergence ticks; threshold TBD-measure, "
            "so divergence caps the verdict at CONDITIONAL"
        )
        return [Finding(id="shadow.divergence", severity=Severity.WARNING, message=message)]
    fraction = diverged / len(ticks)
    if fraction > cap:
        return [
            Finding(
                id="shadow.divergence",
                severity=Severity.WARNING,
                message=f"divergence fraction {fraction} > {cap}",
            )
        ]
    return []


def evaluate_promotion(bundle_dir: Path, thresholds: Gate2Thresholds) -> Gate2Result:
    return run_gate(
        "promotion",
        Path(bundle_dir),
        PROMOTION_FILES,
        lambda d: _evaluate(d, thresholds),
    )


def _tick_sources(ticks: list[TickRecord]) -> tuple[list[TickRecord], list[TickRecord], bool]:
    sources = {row.source for row in ticks}
    if "LEGACY" in sources and len(sources) > 1:
        raise InvalidEvidence("ticks.sources", "legacy and explicit tick sources are mixed")
    for source in sorted(sources):
        mine = [row for row in ticks if row.source == source]
        if [row.tick for row in mine] != list(range(len(mine))):
            name = "ticks.jsonl" if source == "LEGACY" else source
            raise InvalidEvidence("ticks.sequence", f"{name} tick indices are not 0..n-1 in order")
    explicit = bool(sources - {"LEGACY"})
    if not explicit:
        return ticks, ticks, False
    bench = [row for row in ticks if row.source == "AUTONOMOUS_LOOP_BENCH"]
    if any(row.shadow_divergence for row in bench):
        raise InvalidEvidence("ticks.sources", "loop-bench ticks cannot claim SHADOW divergence")
    return bench, [row for row in ticks if row.source == "SHADOW"], True


def _evaluate(
    bundle_dir: Path, thresholds: Gate2Thresholds
) -> tuple[list[Finding], dict[str, Any]]:
    limits = thresholds.promotion
    header = read_json(bundle_dir, "promotion.json", PromotionHeader)
    if header.gate_thresholds_digest != thresholds.digest():
        raise InvalidEvidence(
            "thresholds.version",
            f"bundle binds thresholds {header.gate_thresholds_digest}, the gate runs version "
            f"{thresholds.gate_thresholds_version} ({thresholds.digest()})",
        )
    ticks = read_jsonl(bundle_dir, "ticks.jsonl", TickRecord)
    frames = read_jsonl(bundle_dir, "envelope.jsonl", EnvelopeFrame)
    injections = read_jsonl(bundle_dir, "injections.jsonl", InjectionRecord)
    latency_ticks, shadow_ticks, explicit = _tick_sources(ticks)
    if thresholds.gate_thresholds_version >= 3 and not explicit:
        raise InvalidEvidence(
            "ticks.sources", "threshold versions >= 3 require explicit tick sources"
        )
    unknown = sorted({row.injection_class for row in injections} - set(limits.injections.classes))
    if unknown:
        raise InvalidEvidence("injections.unknown_class", f"no thresholds for classes {unknown}")
    early = [
        row.seed
        for row in injections
        if row.reaction_tick is not None and row.reaction_tick < row.deadline_tick
    ]
    if early:
        raise InvalidEvidence("injections.sequence", f"reaction before deadline for seeds {early}")
    measurements: dict[str, Any] = {
        "checkpoint_digest": header.checkpoint_digest,
        "gate_thresholds_version": thresholds.gate_thresholds_version,
        "percentile_method": "nearest-rank",
    }
    if explicit:
        measurements["shadow_ticks"] = len(shadow_ticks)
    findings = [
        *_latency(latency_ticks, limits.latency, measurements),
        *_envelope(frames, limits.envelope, measurements),
        *_injections(injections, limits.injections, measurements),
        *_shadow(shadow_ticks, limits.shadow, measurements),
    ]
    if explicit:
        measurements.update(
            latency_source="AUTONOMOUS_LOOP_BENCH hold-still stub",
            latency_omitted=[
                "learned-policy inference",
                "motion-dependent servo/bus load",
                "rollout dataset/video work after Goal_Position write",
            ],
            promotion_scope="replayed SHADOW envelope; stub L_loop; SHADOW chunk turnaround",
        )
        chunks = (
            read_jsonl(bundle_dir, "chunks.jsonl", ChunkRecord)
            if (bundle_dir / "chunks.jsonl").is_file()
            else []
        )
        findings += _chunk_turnaround(chunks, limits.chunk_turnaround, measurements)
    if explicit and not shadow_ticks:
        findings.append(_hard("shadow.sample_size", "ticks.jsonl holds no SHADOW ticks"))
    return findings, measurements
