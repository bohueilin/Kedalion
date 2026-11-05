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


def _rows(rows: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    if rows is None:
        raise ValueError("planted mutation needs rows that the clean control writes")
    return rows


def _first(rows: list[dict[str, Any]] | None, injection_class: str) -> dict[str, Any]:
    return next(r for r in _rows(rows) if r["injection_class"] == injection_class)


def _slow_p99(c: PromotionContent, t: Gate2Thresholds) -> None:
    ticks = _rows(c.ticks)
    for row in ticks[len(ticks) - len(ticks) // 50 :]:
        row["l_loop_ms"] = t.promotion.latency.p99_max_ms * 2


def _slow_p50(c: PromotionContent, t: Gate2Thresholds) -> None:
    middle = (t.promotion.latency.p50_max_ms + t.promotion.latency.p99_max_ms) / 2
    for row in _rows(c.ticks):
        row["l_loop_ms"] = middle


def _short_run(c: PromotionContent, t: Gate2Thresholds) -> None:
    del _rows(c.ticks)[t.promotion.latency.min_ticks - 1 :]


def _tick_gap(c: PromotionContent, _: Gate2Thresholds) -> None:
    del _rows(c.ticks)[5]


def _corrupt_tick(c: PromotionContent, _: Gate2Thresholds) -> None:
    _rows(c.ticks)[3]["l_loop_ms"] = "fast"


def _divergence(c: PromotionContent, _: Gate2Thresholds) -> None:
    _rows(c.ticks)[7]["shadow_divergence"] = True


def _envelope_violation(c: PromotionContent, _: Gate2Thresholds) -> None:
    _rows(c.frames)[150]["violations"] = ["table_cage"]


def _late_camera_freeze(c: PromotionContent, _: Gate2Thresholds) -> None:
    _first(c.injections, "camera_freeze")["reaction_tick"] += 1


def _stall_wrong_reaction(c: PromotionContent, _: Gate2Thresholds) -> None:
    _first(c.injections, "inference_stall")["reaction"] = "FAULT_LATCHED"


def _stall_never_reacted(c: PromotionContent, _: Gate2Thresholds) -> None:
    row = _first(c.injections, "inference_stall")
    row["reaction_tick"], row["reaction"] = None, None


def _too_few_camera_freezes(c: PromotionContent, _: Gate2Thresholds) -> None:
    rows = _rows(c.injections)
    rows.remove(_first(rows, "camera_freeze"))


def _no_inference_stalls(c: PromotionContent, _: Gate2Thresholds) -> None:
    c.injections = [r for r in _rows(c.injections) if r["injection_class"] != "inference_stall"]


def _unknown_class(c: PromotionContent, _: Gate2Thresholds) -> None:
    row = dict(_first(c.injections, "camera_freeze"), injection_class="estop_bench")
    _rows(c.injections).append(row)


def _drop_injections_file(c: PromotionContent, _: Gate2Thresholds) -> None:
    c.injections = None


def _wrong_thresholds(c: PromotionContent, _: Gate2Thresholds) -> None:
    c.header["gate_thresholds_digest"] = "0" * 64


def _tamper_header(bundle_dir: Path) -> None:
    header = bundle_dir / "promotion.json"
    header.write_bytes(header.read_bytes().replace(FIXTURE_CHECKPOINT.encode(), b"9" * 64))


INVALID = Gate2Verdict.INVALID_EVIDENCE
NOT_PROVEN = Gate2Verdict.NOT_PROVEN

PROMOTION_PLANTED: tuple[Planted, ...] = (
    Planted("tampered_after_seal", INVALID, "evidence.integrity", after_seal=_tamper_header),
    Planted("missing_injections_file", INVALID, "evidence.topology", _drop_injections_file),
    Planted("corrupt_tick_line", INVALID, "evidence.parse", _corrupt_tick),
    Planted("thresholds_digest_mismatch", INVALID, "thresholds.version", _wrong_thresholds),
    Planted("tick_gap", INVALID, "ticks.sequence", _tick_gap),
    Planted("unknown_injection_class", INVALID, "injections.unknown_class", _unknown_class),
    Planted(
        "forged_verdict_over_slow_p99",
        INVALID,
        "bundle.verdict",
        _slow_p99,
        forge_proven_verdict("promotion"),
    ),
    Planted("slow_p99", NOT_PROVEN, "latency.p99", _slow_p99),
    Planted("slow_p50", NOT_PROVEN, "latency.p50", _slow_p50),
    Planted("short_tick_run", NOT_PROVEN, "latency.sample_size", _short_run),
    Planted("envelope_violation", NOT_PROVEN, "envelope.violations", _envelope_violation),
    Planted(
        "late_camera_freeze",
        NOT_PROVEN,
        "injections.camera_freeze.reaction",
        _late_camera_freeze,
    ),
    Planted(
        "stall_wrong_reaction",
        NOT_PROVEN,
        "injections.inference_stall.reaction",
        _stall_wrong_reaction,
    ),
    Planted(
        "stall_never_reacted",
        NOT_PROVEN,
        "injections.inference_stall.reaction",
        _stall_never_reacted,
    ),
    Planted(
        "too_few_camera_freezes",
        NOT_PROVEN,
        "injections.camera_freeze.count",
        _too_few_camera_freezes,
    ),
    Planted(
        "required_class_absent",
        NOT_PROVEN,
        "injections.inference_stall.count",
        _no_inference_stalls,
    ),
    Planted("shadow_divergence", Gate2Verdict.CONDITIONAL, "shadow.divergence", _divergence),
)
