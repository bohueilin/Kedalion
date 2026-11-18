"""Gate 2 post-session verdict over an EVAL_ROLLOUT bundle: the only evidence-ladder rung mover.

A pure function of stored bytes. It reads session.json (SessionHeader), eval_spec.json (the
frozen ExperimentSpec, canonical bytes), rollouts.jsonl (RolloutRecord per evaluation episode) and
aa_block.jsonl (AARecord per A/A rollout). Counted success follows Table 7d: intervened,
fault-terminated and timed-out episodes count as failures. Guardrails are non-compensatory
(Table 7c); a primary-condition n below min_n_claim is a pilot, not a success-rate claim (Table 7a).
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.bringup.grade_seal import GRADES_DIR, UNBLINDING, verify_grade_seals
from kedalion.evidence.canonical import sha256_hex
from kedalion.experiments.aa import AAFloor, compute_aa_floor
from kedalion.experiments.spec import (
    ConditionName,
    ExperimentSpec,
    FrozenSpecMismatch,
    IcId,
    Sha256,
    UtcTimestamp,
    check_frozen,
)
from kedalion.gates.gate2_common import (
    Gate2Result,
    InvalidEvidence,
    read_json,
    read_jsonl,
    run_gate,
)
from kedalion.gates.gate2_thresholds import Gate2Thresholds, PostSessionThresholds
from kedalion.gates.verdicts import Finding, Severity
from kedalion.stats import wilson_interval

POST_SESSION_FILES = (
    "session.json",
    "eval_spec.json",
    "rollouts.jsonl",
    "aa_block.jsonl",
)


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)


GRADING_DIR = "grading"
GRADING_BLOCKS = ("evaluation", "aa")


class GradingLayout(_Record):
    """Run 8 N3: version 1 retains each block's grading proof under grading/<block>/:
    schedule.json, the reconciled grades.jsonl and, for a SEALED block, grades/<grader>.json
    and unblinding.json. LEGACY_UNSEALED declares a block graded without seals."""

    version: Literal[1]
    blocks: dict[Literal["evaluation", "aa"], Literal["SEALED", "LEGACY_UNSEALED"]]


class SessionHeader(_Record):
    kind: Literal["EVAL_ROLLOUT"]
    session_id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")]
    spec_digest: Sha256
    gate_thresholds_digest: Sha256
    # Run 8 N3: absent in bundles written before the portable grading layout (read as before).
    grading_layout: GradingLayout | None = None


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
    # Table 6 / 8c descriptive fields; G3's verdict rules do not use these.
    clamp_rate: Annotated[float, Field(ge=0.0, le=1.0)] | None = None
    clamped: bool | None = None
    soft_clamp_warnings: Annotated[int, Field(ge=0)] | None = None


class AARecord(_Record):
    alias: Literal["AA_1", "AA_2"]
    ic_id: IcId
    checkpoint_digest: Sha256
    started_at_utc: UtcTimestamp
    success: bool


def _hard(finding_id: str, message: str) -> Finding:
    return Finding(id=finding_id, severity=Severity.ERROR, message=message)


def _utc(value: str) -> datetime:
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise InvalidEvidence("rollouts.timestamp", f"invalid UTC timestamp: {value}") from exc


def _check_bindings(
    bundle_dir: Path,
    thresholds: Gate2Thresholds,
    session: SessionHeader,
    spec: ExperimentSpec,
) -> None:
    digest = thresholds.digest()
    if digest != session.gate_thresholds_digest or digest != spec.gate_thresholds_digest:
        raise InvalidEvidence(
            "thresholds.version",
            f"session or spec binds other thresholds than version "
            f"{thresholds.gate_thresholds_version} ({digest})",
        )
    try:
        check_frozen(spec, bundle_dir / "eval_spec.json")
    except FrozenSpecMismatch as exc:
        raise InvalidEvidence("spec.digest", str(exc)) from exc
    if spec.digest() != session.spec_digest:
        raise InvalidEvidence(
            "spec.digest",
            f"session binds spec {session.spec_digest}, eval_spec.json is {spec.digest()}",
        )


def _check_rollouts(
    spec: ExperimentSpec, rollouts: list[RolloutRecord], aa_rows: list[AARecord]
) -> None:
    frozen_at = _utc(spec.frozen_at_utc)
    early = [r.started_at_utc for r in [*rollouts, *aa_rows] if _utc(r.started_at_utc) <= frozen_at]
    if early:
        raise InvalidEvidence(
            "spec.after_rollout",
            f"{len(early)} rollouts started at or before the spec froze",
        )
    if [r.episode_ix for r in rollouts] != list(range(len(rollouts))):
        raise InvalidEvidence(
            "rollouts.sequence",
            "rollouts.jsonl episode_ix values are not 0..n-1 in order",
        )
    foreign = sorted(
        {r.checkpoint_digest for r in [*rollouts, *aa_rows]} - {spec.checkpoint_digest}
    )
    if foreign:
        raise InvalidEvidence(
            "rollouts.checkpoint",
            f"rollouts ran checkpoints outside the spec: {foreign}",
        )
    planned = {plan.name: Counter(plan.schedule) for plan in spec.conditions}
    observed: dict[str, Counter[str]] = {}
    for r in rollouts:
        observed.setdefault(r.condition, Counter())[r.ic_id] += 1
    if observed != planned:
        counts = {
            name: (
                planned.get(name, Counter()).total(),
                observed.get(name, Counter()).total(),
            )
            for name in sorted(set(planned) | set(observed))
        }
        raise InvalidEvidence(
            "rollouts.schedule",
            f"rollouts differ from the frozen schedule (planned, observed): {counts}",
        )
    # F-06: episode order is the realized launch order, and each condition's IC sequence in that
    # order is its frozen schedule (equal multisets above can still hide a reordering).
    for block, rows in (("evaluation", rollouts), ("aa", aa_rows)):
        starts = [_utc(r.started_at_utc) for r in rows]
        late = [ix for ix in range(1, len(starts)) if starts[ix] < starts[ix - 1]]
        if late:
            raise InvalidEvidence(
                "rollouts.order",
                f"{block}: episodes {late} started before the episode preceding them",
            )
    for plan in spec.conditions:
        realized = tuple(r.ic_id for r in rollouts if r.condition == plan.name)
        if realized != plan.schedule:
            first = next(
                i for i, (a, b) in enumerate(zip(realized, plan.schedule, strict=True)) if a != b
            )
            raise InvalidEvidence(
                "rollouts.order",
                f"{plan.name} rollouts leave the frozen schedule order at position {first}",
            )


def _layout(message: str) -> InvalidEvidence:
    return InvalidEvidence("grading.layout", message)


def _retained_digests(bundle_dir: Path) -> dict[str, str]:
    """Bundle-relative path -> SHA-256 of every `retained` step in steps.jsonl."""
    try:
        lines = (bundle_dir / "steps.jsonl").read_text(encoding="utf-8").splitlines()
        steps = [json.loads(line) for line in lines]
        return {step["retained"]: step["sha256"] for step in steps if "retained" in step}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise _layout(f"steps.jsonl: retained grading inputs unreadable ({exc})") from exc


def _grading_block(bundle_dir: Path, block: str, declared: str, retained: dict) -> dict:
    """One block's retained proof: required files present, bound, and seals re-verified."""
    folder = bundle_dir / GRADING_DIR / block
    seals = sorted((folder / GRADES_DIR).glob("*.json"))
    required = ["schedule.json", "grades.jsonl"]
    if declared == "SEALED":
        required.append(UNBLINDING)
    missing = [name for name in required if not (folder / name).is_file()]
    if declared == "SEALED" and not missing:
        try:
            bound = json.loads((folder / UNBLINDING).read_bytes())["grade_seals"]
        except (ValueError, KeyError, TypeError) as exc:
            raise _layout(f"{block}/{UNBLINDING}: unreadable") from exc
        if not isinstance(bound, dict):
            raise _layout(f"{block}/{UNBLINDING}: grade_seals must be a map")
        names = {path.name for path in seals}
        missing += [f"{GRADES_DIR}/{name}" for name in sorted(bound) if name not in names]
        if not seals and not bound:
            missing.append(f"{GRADES_DIR}/<grader>.json")
    elif declared == "LEGACY_UNSEALED" and seals:
        raise _layout(f"{block}: declared LEGACY_UNSEALED but carries grade seals")
    if missing:
        raise _layout(f"{block}: required grading input(s) missing: {', '.join(missing)}")
    files = {
        path.relative_to(bundle_dir).as_posix(): sha256_hex(path.read_bytes())
        for path in folder.rglob("*")
        if path.is_file()
    }
    prefix = f"{GRADING_DIR}/{block}/"
    named = {name: digest for name, digest in retained.items() if name.startswith(prefix)}
    if files != named:
        unbound = sorted(set(files.items()) ^ set(named.items()))
        raise InvalidEvidence(
            "grading.binding", f"{block}: retained files differ from steps.jsonl: {unbound}"
        )
    report = verify_grade_seals(folder, folder / "grades.jsonl")
    if report.status != declared:
        raise InvalidEvidence(
            "grading.seals",
            f"{block}: declared {declared}, verified {report.status}: {'; '.join(report.failures)}",
        )
    return {
        "status": report.status,
        "graders": report.graders,
        "solo_fallback": report.solo_fallback,
        "independence": report.independence,
    }


def _graded_slots(bundle_dir: Path, block: str) -> list[tuple[dict, dict]]:
    """(slot, reconciled grade) in schedule order, the order the writer joined rows in."""
    folder = bundle_dir / GRADING_DIR / block
    try:
        schedule = json.loads((folder / "schedule.json").read_bytes())
        lines = (folder / "grades.jsonl").read_text(encoding="utf-8").splitlines()
        by_order = {row["order"]: row for row in map(json.loads, lines)}
        if any(not isinstance(slot.get("ic_id"), str) for slot in schedule):
            raise _layout(f"{block}: retained schedule slot missing its IC id")
        return [(slot, by_order[slot["order"]]) for slot in schedule]
    except (ValueError, KeyError, TypeError) as exc:
        raise _layout(f"{block}: retained schedule or grades unreadable") from exc


def _row_failures(
    bundle_dir: Path, spec: ExperimentSpec, rollouts: list[RolloutRecord], aa: list[AARecord]
) -> list[str]:
    """Rows G3 counts must follow the retained reconciled grades (eval_bundle's mapping).

    A fault seen only by the launcher (exit code, HOLD/PARK/READ_FAIL) is not retained in the
    grading proof, so it may add a fault or an A/A failure; it can never add a success."""
    failures = []
    graded = _graded_slots(bundle_dir, "evaluation")
    if len(graded) != len(rollouts):
        failures.append(f"evaluation: {len(rollouts)} rows, {len(graded)} graded slots")
    for row, (slot, grade) in zip(rollouts, graded, strict=False):
        expected = (
            slot["ic_id"],
            slot["alias"],
            grade.get("success"),
            grade.get("intervened"),
            grade.get("duration_s"),
            grade.get("timed_out"),
        )
        found = (
            row.ic_id,
            row.alias,
            row.success,
            row.hard_intervention,
            row.duration_s,
            row.duration_s > spec.timeout_s,
        )
        if found != expected or (grade.get("fault") and not row.fault_terminated):
            failures.append(f"evaluation episode {row.episode_ix}: differs from its graded slot")
    graded = _graded_slots(bundle_dir, "aa")
    names = dict(zip(sorted({slot["alias"] for slot, _ in graded}), ("AA_1", "AA_2"), strict=False))
    if len(graded) != len(aa):
        failures.append(f"aa: {len(aa)} rows, {len(graded)} graded slots")
    for ix, (row, (slot, grade)) in enumerate(zip(aa, graded, strict=False)):
        counted = grade.get("success") is True and not any(
            grade.get(name) for name in ("intervened", "timed_out", "fault")
        )
        if (row.ic_id, row.alias) != (slot["ic_id"], names.get(slot["alias"])) or (
            row.success and not counted
        ):
            failures.append(f"aa row {ix}: differs from its graded slot")
    return failures


def _check_grading(
    bundle_dir: Path,
    session: SessionHeader,
    spec: ExperimentSpec,
    rollouts: list[RolloutRecord],
    aa_rows: list[AARecord],
) -> dict[str, Any] | None:
    """Run 8 N3: re-verify the retained grading proof from the bundle's own bytes.

    No layout (a bundle written before Run 8) reads as before and adds no measurement; a
    grading/ folder without the session's declaration is refused as ambiguous. Local digests
    and order only: this is no signature and makes no authenticity claim."""
    layout = session.grading_layout
    if layout is None:
        if (bundle_dir / GRADING_DIR).exists():
            raise _layout(f"{GRADING_DIR}/ present but session.json declares no grading_layout")
        return None
    if set(layout.blocks) != set(GRADING_BLOCKS):
        raise _layout(f"grading_layout must declare {', '.join(GRADING_BLOCKS)}")
    retained = _retained_digests(bundle_dir)
    blocks = {
        block: _grading_block(bundle_dir, block, layout.blocks[block], retained)
        for block in GRADING_BLOCKS
    }
    failures = _row_failures(bundle_dir, spec, rollouts, aa_rows)
    if failures:
        raise InvalidEvidence("grading.rows", "; ".join(failures[:5]))
    return {"layout_version": layout.version, "blocks": blocks}


def _aa_floor(
    spec: ExperimentSpec, aa_rows: list[AARecord], limits: PostSessionThresholds
) -> AAFloor:
    runs = {
        "AA_1": Counter(r.ic_id for r in aa_rows if r.alias == "AA_1"),
        "AA_2": Counter(r.ic_id for r in aa_rows if r.alias == "AA_2"),
    }
    once = all(count == 1 for counter in runs.values() for count in counter.values())
    if not runs["AA_1"] or set(runs["AA_1"]) != set(runs["AA_2"]) or not once:
        raise InvalidEvidence(
            "aa.block_shape",
            "the A/A block needs every IC exactly once under AA_1 and under AA_2",
        )
    if spec.aa_schedule is not None and set(runs["AA_1"]) != set(spec.aa_schedule):
        raise InvalidEvidence(
            "aa.schedule",
            f"the A/A ICs differ from the frozen aa_schedule (ran {len(runs['AA_1'])} per "
            f"alias, the spec lists {len(spec.aa_schedule)})",
        )
    success = {(r.alias, r.ic_id): r.success for r in aa_rows}
    outcomes = {ic: (success[("AA_1", ic)], success[("AA_2", ic)]) for ic in sorted(runs["AA_1"])}
    return compute_aa_floor(spec.aa_floor_id, outcomes, limits.aa_quantile)


def _condition_stats(
    spec: ExperimentSpec, rollouts: list[RolloutRecord], name: str
) -> dict[str, Any]:
    rows = [r for r in rollouts if r.condition == name]
    timed_out = [r.duration_s > spec.timeout_s for r in rows]
    counted = [
        r.success and not r.hard_intervention and not r.fault_terminated and not late
        for r, late in zip(rows, timed_out, strict=True)
    ]
    k, n = sum(counted), len(rows)
    low, high = wilson_interval(k, n)
    return {
        "k": k,
        "n": n,
        "wilson_low": low,
        "wilson_high": high,
        "graded_success": sum(r.success for r in rows),
        "hard_intervention_episodes": sum(r.hard_intervention for r in rows),
        "fault_terminated": sum(r.fault_terminated for r in rows),
        "timed_out": sum(timed_out),
    }


def _guardrails(
    spec: ExperimentSpec,
    rollouts: list[RolloutRecord],
    conditions: dict[str, dict[str, Any]],
    limits: PostSessionThresholds,
) -> list[Finding]:
    findings = []
    breaches = [
        f"{name} {stats['hard_intervention_episodes']}/{stats['n']}"
        for name, stats in conditions.items()
        if stats["hard_intervention_episodes"] * limits.hard_intervention_per_rollouts
        > limits.hard_intervention_episodes_max * stats["n"]
    ]
    if breaches:
        rule = (
            f"> {limits.hard_intervention_episodes_max} per {limits.hard_intervention_per_rollouts}"
        )
        findings.append(
            _hard(
                "guardrail.hard_interventions",
                f"hard-intervention episodes {rule}: {breaches}",
            )
        )
    hot = [r.episode_ix for r in rollouts if r.max_motor_temp_c >= limits.motor_temp_max_c]
    if hot:
        findings.append(
            _hard(
                "guardrail.motor_temperature",
                f"episodes {hot} reached >= {limits.motor_temp_max_c} C",
            )
        )
    drifted = [r.episode_ix for r in rollouts if r.calibration_hash != spec.calibration_hash]
    if drifted:
        findings.append(
            _hard(
                "guardrail.calibration_hash",
                f"episodes {drifted} ran under another calibration",
            )
        )
    return findings


def evaluate_post_session(bundle_dir: Path, thresholds: Gate2Thresholds) -> Gate2Result:
    return run_gate(
        "post_session",
        Path(bundle_dir),
        POST_SESSION_FILES,
        lambda d: _evaluate(d, thresholds),
    )


def _evaluate(
    bundle_dir: Path, thresholds: Gate2Thresholds
) -> tuple[list[Finding], dict[str, Any]]:
    limits = thresholds.post_session
    session = read_json(bundle_dir, "session.json", SessionHeader)
    spec = read_json(bundle_dir, "eval_spec.json", ExperimentSpec)
    rollouts = read_jsonl(bundle_dir, "rollouts.jsonl", RolloutRecord)
    aa_rows = read_jsonl(bundle_dir, "aa_block.jsonl", AARecord)
    _check_bindings(bundle_dir, thresholds, session, spec)
    grading = _check_grading(bundle_dir, session, spec, rollouts, aa_rows)
    _check_rollouts(spec, rollouts, aa_rows)
    floor = _aa_floor(spec, aa_rows, limits)
    conditions = {
        plan.name: _condition_stats(spec, rollouts, plan.name) for plan in spec.conditions
    }
    measurements: dict[str, Any] = {
        "session_id": session.session_id,
        "spec_digest": spec.digest(),
        "checkpoint_digest": spec.checkpoint_digest,
        "gate_thresholds_version": thresholds.gate_thresholds_version,
        "primary_condition": spec.primary_condition,
        "timeout_s": spec.timeout_s,
        "n_training_seeds": spec.n_training_seeds,
        "conditions": conditions,
        "aa_floor": floor.model_dump(mode="json"),
    }
    if grading is not None:  # a legacy bundle's stored verdict stays reproducible
        measurements["grading"] = grading
    findings = []
    if floor.status == "SETUP_DRIFT":
        message = (
            f"A/A |delta| {floor.delta_abs:.3f} beyond the {floor.quantile} band {floor.band:.3f} "
            f"at pooled rate {floor.pooled_rate:.3f}: setup drift, not policy merit"
        )
        findings.append(Finding(id="aa.setup_drift", severity=Severity.CRITICAL, message=message))
    findings += _guardrails(spec, rollouts, conditions, limits)
    primary = conditions[spec.primary_condition]
    if primary["n"] < limits.min_n_claim:
        findings.append(
            _hard(
                "claim.sample_size",
                f"n = {primary['n']} < {limits.min_n_claim}: pilot, not a success-rate claim",
            )
        )
    if primary["k"] < spec.success_k_min:
        findings.append(
            _hard(
                "primary.success_rule",
                f"{primary['k']}/{primary['n']} counted successes < preregistered "
                f"{spec.success_k_min}",
            )
        )
    return findings, measurements
