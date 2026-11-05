"""Gate 2 fixture bundles: a clean control per gate and planted regressions that MUST flip it.

The clean controls MUST evaluate PROVEN. Every planted regression names the verdict and driving
finding it MUST produce. Bundles are built in code so they always bind the current thresholds.
All digests below are fixture data, not real artifacts.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.verdicts import Gate2Verdict

FIXTURE_CHECKPOINT = "1" * 64


def write_json(path: Path, obj: Any) -> None:
    path.write_bytes(canonical_json_bytes(obj) + b"\n")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_bytes(b"".join(canonical_json_bytes(row) + b"\n" for row in rows))


@dataclass(frozen=True)
class Planted:
    """A named defect: `before_seal` edits the content, `after_seal` tampers with written files."""

    name: str
    expected_verdict: Gate2Verdict
    expected_finding: str
    before_seal: Callable[[Any, Gate2Thresholds], None] | None = None
    after_seal: Callable[[Path], None] | None = None


def forge_proven_verdict(gate: str) -> Callable[[Path], None]:
    """After-seal hook: store a PROVEN verdict.json and re-manifest, as a forger would."""

    def forge(bundle_dir: Path) -> None:
        forged = {
            "driving_finding": "all_criteria_passed",
            "findings": [],
            "gate": gate,
            "measurements": {},
            "verdict": "PROVEN",
        }
        write_json(bundle_dir / "verdict.json", forged)
        write_manifest(bundle_dir)
        write_sha256sums(bundle_dir)

    return forge


@dataclass
class PromotionContent:
    header: dict[str, Any]
    ticks: list[dict[str, Any]] | None
    frames: list[dict[str, Any]] | None
    injections: list[dict[str, Any]] | None


def promotion_content(thresholds: Gate2Thresholds) -> PromotionContent:
    limits = thresholds.promotion
    nominal_ms = limits.latency.p50_max_ms / 2
    ticks = [
        {"tick": i, "l_loop_ms": nominal_ms, "shadow_divergence": False}
        for i in range(limits.latency.min_ticks)
    ]
    frames = [{"episode_ix": e, "frame": f, "violations": []} for e in range(3) for f in range(100)]
    injections = []
    for name, rule in limits.injections.classes.items():
        for seed in range(limits.injections.min_per_class):
            deadline = 100 + 10 * seed
            injections.append(
                {
                    "injection_class": name,
                    "seed": seed,
                    "deadline_tick": deadline,
                    "reaction_tick": deadline + rule.max_latency_ticks,
                    "reaction": rule.expected_reactions[0],
                }
            )
    header = {
        "kind": "PROMOTION",
        "checkpoint_digest": FIXTURE_CHECKPOINT,
        "gate_thresholds_digest": thresholds.digest(),
    }
    return PromotionContent(header=header, ticks=ticks, frames=frames, injections=injections)


def write_promotion(bundle_dir: Path, content: PromotionContent) -> Path:
    bundle_dir.mkdir(parents=True, exist_ok=True)
    write_json(bundle_dir / "promotion.json", content.header)
    for name, rows in (
        ("ticks.jsonl", content.ticks),
        ("envelope.jsonl", content.frames),
        ("injections.jsonl", content.injections),
    ):
        if rows is not None:
            write_jsonl(bundle_dir / name, rows)
    return bundle_dir


def build_promotion_bundle(
    bundle_dir: Path, thresholds: Gate2Thresholds, planted: Planted | None = None
) -> Path:
    content = promotion_content(thresholds)
    if planted is not None and planted.before_seal is not None:
        planted.before_seal(content, thresholds)
    write_promotion(bundle_dir, content)
    write_manifest(bundle_dir)
    write_sha256sums(bundle_dir)
    if planted is not None and planted.after_seal is not None:
        planted.after_seal(bundle_dir)
    return bundle_dir
