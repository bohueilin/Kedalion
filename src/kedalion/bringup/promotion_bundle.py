"""Promotion bundle producer: G3's promotion gate input, built from stored session evidence.

Appendix Table 8d guard 1 (claim under test: "within envelope and latency budget", never task
competence). Inputs, all stored bytes:

- shadow.json of a supervised SHADOW session (kedalion.bringup.shadow.shadow_record): one entry
  per supervisor tick with t_loop_start and t_send_end (perf_counter_ns; Table 7d L_loop = tick
  start to the return of the Goal_Position sync-write), the predicted chunks, the human actions
  and the checkpoint's SHA-256;
- an envelope check of every predicted action frame: G6's replay gate (joint ranges, contacts,
  cage, gravity torque; appendix Table 9 Deliverable 1), see envelope_check;
- Table 8e injection logs: the injections.jsonl attachment (one G3 InjectionRecord per line) of
  sealed evidence directories, each bound to a committed 8e-row exit record by its SHA256SUMS.

Output, in a new directory: promotion.json, ticks.jsonl, envelope.jsonl, injections.jsonl (G3's
PromotionHeader, TickRecord, EnvelopeFrame, InjectionRecord) and steps.jsonl (G2 hash chain
naming the SHADOW record, the envelope check's inputs (SHA-256 of the sim config, the joint
mapping and each calibration file; the base offset, yaw and payload) and every injection log
with its digest), sealed by G2's seal_bundle with G3's evaluate_promotion, so verdict.json
re-derives from the stored bytes. A
tick diverges (Table 8c, diagnostic) when a chunk's action for it at one of the horizons differs
from the human action by more than shadow.divergence_limit of configs/bringup/block1.yaml; while
that limit is TBD-measure (null) any difference counts, and G3 caps the verdict at CONDITIONAL.

`uv run python -m kedalion.bringup.promotion_bundle --shadow S/shadow.json --session-dir S
 --injections E [--injections E ...] --bundle-dir B --calibration left=P --calibration right=P
 [--base-offset-m X Y Z --right-yaw-rad R --payload-kg M]`
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.experiments.spec import Sha256

NS_PER_MS = 1_000_000  # unit conversion
FrameCheck = Callable[[Mapping[str, float]], Iterable[str]]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ShadowTick(_Model):
    tick: int = Field(ge=0)
    t_loop_start: int
    t_send_end: int


class ShadowChunk(_Model):
    tick: int = Field(ge=0)
    t_start: int
    t_end: int
    chunk: list[dict[str, float]]


class ShadowRecord(_Model):
    schema_version: Literal[1]
    checkpoint_sha256: Sha256
    horizons: tuple[int, ...]
    ticks: list[ShadowTick]
    chunks: list[ShadowChunk]
    human: list[dict[str, float]]
    divergence: dict[str, Any]


def divergence_flags(record: ShadowRecord, limit: float | None) -> list[bool]:
    """Per tick: does a chunk's action for it, at one of the horizons, differ from the human
    action by more than limit (any difference while limit is None)?"""
    bound = 0.0 if limit is None else limit
    flags = [False] * len(record.human)
    for chunk in record.chunks:
        for h in record.horizons:
            t = chunk.tick + h
            if h >= len(chunk.chunk) or t >= len(flags):
                continue
            human = record.human[t]
            flags[t] |= any(
                abs(value - human[key]) > bound
                for key, value in chunk.chunk[h].items()
                if key in human
            )
    return flags


def tick_rows(record: ShadowRecord, limit: float | None) -> list[dict[str, Any]]:
    """G3 TickRecord rows; the tap's tick numbers are kept, so a gap stays visible to the gate."""
    flags = divergence_flags(record, limit)
    return [
        {
            "tick": t.tick,
            "l_loop_ms": (t.t_send_end - t.t_loop_start) / NS_PER_MS,
            "shadow_divergence": flags[i] if i < len(flags) else False,
        }
        for i, t in enumerate(record.ticks)
    ]
