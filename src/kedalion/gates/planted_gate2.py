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
from kedalion.experiments.spec import ExperimentSpec, spec_file_bytes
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
    chunks: list[dict[str, Any]] | None = None


def promotion_content(thresholds: Gate2Thresholds) -> PromotionContent:
    limits = thresholds.promotion
    nominal_ms = limits.latency.p50_max_ms / 2
    ticks = [
        {"tick": i, "l_loop_ms": nominal_ms, "shadow_divergence": False}
        for i in range(limits.latency.min_ticks)
    ]
    chunks = None
    if thresholds.gate_thresholds_version >= 3:
        ticks = [dict(row, source="AUTONOMOUS_LOOP_BENCH") for row in ticks]
        ticks.append(dict(ticks[0], source="SHADOW"))
        chunks = [
            {"chunk": 0, "t_start": 0, "t_end": int(limits.chunk_turnaround.budget_s * 1e9 / 2)}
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
    return PromotionContent(
        header=header, ticks=ticks, frames=frames, injections=injections, chunks=chunks
    )


def write_promotion(bundle_dir: Path, content: PromotionContent) -> Path:
    bundle_dir.mkdir(parents=True, exist_ok=True)
    write_json(bundle_dir / "promotion.json", content.header)
    for name, rows in (
        ("ticks.jsonl", content.ticks),
        ("envelope.jsonl", content.frames),
        ("injections.jsonl", content.injections),
        ("chunks.jsonl", content.chunks),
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
    ticks = [row for row in _rows(c.ticks) if row.get("source") != "SHADOW"]
    for row in ticks[len(ticks) - len(ticks) // 50 :]:
        row["l_loop_ms"] = t.promotion.latency.p99_max_ms * 2


def _slow_p50(c: PromotionContent, t: Gate2Thresholds) -> None:
    middle = (t.promotion.latency.p50_max_ms + t.promotion.latency.p99_max_ms) / 2
    for row in _rows(c.ticks):
        if row.get("source") == "SHADOW":
            continue
        row["l_loop_ms"] = middle


def _short_run(c: PromotionContent, t: Gate2Thresholds) -> None:
    del _rows(c.ticks)[t.promotion.latency.min_ticks - 1]


def _tick_gap(c: PromotionContent, _: Gate2Thresholds) -> None:
    del _rows(c.ticks)[5]


def _corrupt_tick(c: PromotionContent, _: Gate2Thresholds) -> None:
    _rows(c.ticks)[3]["l_loop_ms"] = "fast"


def _divergence(c: PromotionContent, _: Gate2Thresholds) -> None:
    ticks = _rows(c.ticks)
    row = next((row for row in ticks if row.get("source") == "SHADOW"), ticks[7])
    row["shadow_divergence"] = True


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


FIXTURE_CALIBRATION = "2" * 64
FIXTURE_IC_TEMPLATES = "3" * 64
FIXTURE_RUBRIC = "4" * 64
FIXTURE_ICS = tuple(f"ic-{i:02d}" for i in range(20))


def fixture_spec(
    thresholds: Gate2Thresholds, *, n_primary: int = 30, success_k_min: int = 21
) -> ExperimentSpec:
    """Stage-A-shaped spec: 20 ID ICs, each once, then seeded repeats; OOD-L exploratory at 10."""
    draft = {
        "experiment_id": "fixture-stage-a",
        "decision_owner": "AUTHOR_SELF_TEST",
        "question": "Fixture: does the checkpoint meet its preregistered ID rule?",
        "task": "task1-portafilter-replica",
        "variation_axis": "condition:ID",
        "conditions": [
            {"name": "ID", "schedule": list((FIXTURE_ICS * 2)[:n_primary])},
            {"name": "OOD-L", "schedule": list(FIXTURE_ICS[:10])},
        ],
        "success_k_min": success_k_min,
        "checkpoint_digest": FIXTURE_CHECKPOINT,
        "checkpoint_rule": "checkpoints/last at the preregistered step",
        "calibration_hash": FIXTURE_CALIBRATION,
        "median_demo_s": 40.0,
        "timeout_factor": 4.0,
        "seeds": {"ic_order_seed": 7, "alias_seed": 11, "training_seeds": [1000]},
        "ic_template_digest": FIXTURE_IC_TEMPLATES,
        "rubric_sha256": FIXTURE_RUBRIC,
        "power_statement": "Fixture power statement.",
        "aa_floor_id": "fixture-aa",
        "blinding_statement": "unblinded pilot",
        "gate_thresholds_digest": thresholds.digest(),
        "frozen_at_utc": "2026-12-01T09:00:00Z",
    }
    return ExperimentSpec.model_validate_json(canonical_json_bytes(draft))


def _stamp(minute: int) -> str:
    return f"2026-12-01T{10 + minute // 60:02d}:{minute % 60:02d}:00Z"


def fixture_rollouts(spec: ExperimentSpec, successes: dict[str, int]) -> list[dict[str, Any]]:
    """Rollouts in schedule order; the first successes[condition] of each condition succeed."""
    rows: list[dict[str, Any]] = []
    for plan in spec.conditions:
        for i, ic_id in enumerate(plan.schedule):
            ix = len(rows)
            rows.append(
                {
                    "episode_ix": ix,
                    "seed": 500 + ix,
                    "condition": plan.name,
                    "ic_id": ic_id,
                    "alias": "P1",
                    "checkpoint_digest": spec.checkpoint_digest,
                    "started_at_utc": _stamp(ix),
                    "duration_s": 50.0,
                    "success": i < successes[plan.name],
                    "hard_intervention": False,
                    "fault_terminated": False,
                    "max_motor_temp_c": 45.0,
                    "calibration_hash": spec.calibration_hash,
                }
            )
    return rows


def fixture_aa_rows(spec: ExperimentSpec, k_aa1: int, k_aa2: int) -> list[dict[str, Any]]:
    """ABBA-interleaved A/A block over the 20 fixture ICs, one run per IC per alias."""
    rows = []
    for i, ic_id in enumerate(FIXTURE_ICS):
        order = ("AA_1", "AA_2") if i % 2 == 0 else ("AA_2", "AA_1")
        for alias in order:
            k = k_aa1 if alias == "AA_1" else k_aa2
            rows.append(
                {
                    "alias": alias,
                    "ic_id": ic_id,
                    "checkpoint_digest": spec.checkpoint_digest,
                    "started_at_utc": f"2026-12-01T09:{10 + len(rows):02d}:00Z",
                    "success": i < k,
                }
            )
    return rows


@dataclass
class PostSessionContent:
    spec: ExperimentSpec
    session: dict[str, Any]
    rollouts: list[dict[str, Any]] | None
    aa_rows: list[dict[str, Any]] | None


def post_session_content(thresholds: Gate2Thresholds) -> PostSessionContent:
    """Clean control: ID 27/30 (the design 3.8 claim example), OOD-L 6/10, A/A 16/20 vs 15/20."""
    spec = fixture_spec(thresholds)
    session = {
        "kind": "EVAL_ROLLOUT",
        "session_id": "fixture-session",
        "spec_digest": spec.digest(),
        "gate_thresholds_digest": thresholds.digest(),
    }
    return PostSessionContent(
        spec=spec,
        session=session,
        rollouts=fixture_rollouts(spec, {"ID": 27, "OOD-L": 6}),
        aa_rows=fixture_aa_rows(spec, 16, 15),
    )


def write_post_session(bundle_dir: Path, content: PostSessionContent) -> Path:
    bundle_dir.mkdir(parents=True, exist_ok=True)
    write_json(bundle_dir / "session.json", content.session)
    (bundle_dir / "eval_spec.json").write_bytes(spec_file_bytes(content.spec))
    if content.rollouts is not None:
        write_jsonl(bundle_dir / "rollouts.jsonl", content.rollouts)
    if content.aa_rows is not None:
        write_jsonl(bundle_dir / "aa_block.jsonl", content.aa_rows)
    return bundle_dir


def build_post_session_bundle(
    bundle_dir: Path, thresholds: Gate2Thresholds, planted: Planted | None = None
) -> Path:
    content = post_session_content(thresholds)
    if planted is not None and planted.before_seal is not None:
        planted.before_seal(content, thresholds)
    write_post_session(bundle_dir, content)
    write_manifest(bundle_dir)
    write_sha256sums(bundle_dir)
    if planted is not None and planted.after_seal is not None:
        planted.after_seal(bundle_dir)
    return bundle_dir


def _id_rows(c: PostSessionContent) -> list[dict[str, Any]]:
    return [r for r in _rows(c.rollouts) if r["condition"] == "ID"]


def _fail_seven_id_successes(
    field: str, value: Any
) -> Callable[[PostSessionContent, Gate2Thresholds], None]:
    """Turn 7 of the 27 ID successes into counted failures: 20/30 < the preregistered 21."""

    def mutate(c: PostSessionContent, _: Gate2Thresholds) -> None:
        for row in _id_rows(c)[20:27]:
            row[field] = value(c) if callable(value) else value

    return mutate


def _swap_spec(c: PostSessionContent, t: Gate2Thresholds) -> None:
    c.spec = fixture_spec(t, success_k_min=10)


def _pilot(c: PostSessionContent, t: Gate2Thresholds) -> None:
    c.spec = fixture_spec(t, n_primary=10, success_k_min=7)
    c.session["spec_digest"] = c.spec.digest()
    c.rollouts = fixture_rollouts(c.spec, {"ID": 9, "OOD-L": 6})
    c.aa_rows = fixture_aa_rows(c.spec, 16, 15)


def _early_rollout(c: PostSessionContent, _: Gate2Thresholds) -> None:
    _rows(c.rollouts)[0]["started_at_utc"] = "2026-12-01T08:59:59Z"


def _foreign_checkpoint(c: PostSessionContent, _: Gate2Thresholds) -> None:
    _rows(c.rollouts)[3]["checkpoint_digest"] = "9" * 64


def _missing_rollout(c: PostSessionContent, _: Gate2Thresholds) -> None:
    _rows(c.rollouts).pop()


def _unscheduled_ic(c: PostSessionContent, _: Gate2Thresholds) -> None:
    _rows(c.rollouts)[0]["ic_id"] = "ic-99"


def _episode_gap(c: PostSessionContent, _: Gate2Thresholds) -> None:
    _rows(c.rollouts)[5]["episode_ix"] = 99


def _corrupt_rollout(c: PostSessionContent, _: Gate2Thresholds) -> None:
    _rows(c.rollouts)[2]["success"] = 1


def _aa_drift(c: PostSessionContent, _: Gate2Thresholds) -> None:
    c.aa_rows = fixture_aa_rows(c.spec, 20, 10)


def _aa_missing_pair(c: PostSessionContent, _: Gate2Thresholds) -> None:
    rows = _rows(c.aa_rows)
    rows.remove(next(r for r in rows if r["alias"] == "AA_2"))


def _drop_aa_file(c: PostSessionContent, _: Gate2Thresholds) -> None:
    c.aa_rows = None


def _wrong_session_thresholds(c: PostSessionContent, _: Gate2Thresholds) -> None:
    c.session["gate_thresholds_digest"] = "0" * 64


def _hard_interventions(c: PostSessionContent, _: Gate2Thresholds) -> None:
    for row in _id_rows(c)[:4]:
        row["hard_intervention"] = True


def _hot_motor(c: PostSessionContent, t: Gate2Thresholds) -> None:
    _rows(c.rollouts)[7]["max_motor_temp_c"] = t.post_session.motor_temp_max_c


def _calibration_drift(c: PostSessionContent, _: Gate2Thresholds) -> None:
    _rows(c.rollouts)[8]["calibration_hash"] = "8" * 64


def _truncate_rollouts(bundle_dir: Path) -> None:
    path = bundle_dir / "rollouts.jsonl"
    lines = path.read_bytes().splitlines(keepends=True)
    path.write_bytes(b"".join(lines[:-1]))


def _timeout(c: PostSessionContent) -> float:
    return c.spec.timeout_s + 1.0


POST_SESSION_PLANTED: tuple[Planted, ...] = (
    Planted(
        "tampered_after_seal",
        INVALID,
        "evidence.integrity",
        after_seal=_truncate_rollouts,
    ),
    Planted("missing_aa_block", INVALID, "evidence.topology", _drop_aa_file),
    Planted("corrupt_rollout_line", INVALID, "evidence.parse", _corrupt_rollout),
    Planted(
        "thresholds_digest_mismatch",
        INVALID,
        "thresholds.version",
        _wrong_session_thresholds,
    ),
    Planted("spec_swapped_after_freeze", INVALID, "spec.digest", _swap_spec),
    Planted("rollout_before_freeze", INVALID, "spec.after_rollout", _early_rollout),
    Planted("episode_sequence_gap", INVALID, "rollouts.sequence", _episode_gap),
    Planted("foreign_checkpoint", INVALID, "rollouts.checkpoint", _foreign_checkpoint),
    Planted("missing_scheduled_rollout", INVALID, "rollouts.schedule", _missing_rollout),
    Planted("unscheduled_ic", INVALID, "rollouts.schedule", _unscheduled_ic),
    Planted("aa_missing_pair", INVALID, "aa.block_shape", _aa_missing_pair),
    Planted("aa_setup_drift", INVALID, "aa.setup_drift", _aa_drift),
    Planted(
        "forged_verdict_below_rule",
        INVALID,
        "bundle.verdict",
        _fail_seven_id_successes("success", False),
        forge_proven_verdict("post_session"),
    ),
    Planted(
        "hard_interventions",
        NOT_PROVEN,
        "guardrail.hard_interventions",
        _hard_interventions,
    ),
    Planted("hot_motor", NOT_PROVEN, "guardrail.motor_temperature", _hot_motor),
    Planted(
        "calibration_drift",
        NOT_PROVEN,
        "guardrail.calibration_hash",
        _calibration_drift,
    ),
    Planted("pilot_sample", NOT_PROVEN, "claim.sample_size", _pilot),
    Planted(
        "below_rule",
        NOT_PROVEN,
        "primary.success_rule",
        _fail_seven_id_successes("success", False),
    ),
    Planted(
        "timeouts_count_as_failures",
        NOT_PROVEN,
        "primary.success_rule",
        _fail_seven_id_successes("duration_s", _timeout),
    ),
    Planted(
        "faults_count_as_failures",
        NOT_PROVEN,
        "primary.success_rule",
        _fail_seven_id_successes("fault_terminated", True),
    ),
)
