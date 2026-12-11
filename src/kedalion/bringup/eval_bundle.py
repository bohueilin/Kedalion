"""EVAL_ROLLOUT bundle producer: G3's post-session gate input from the blinded launcher's records.

Per slot, `eval_cli run` writes rollouts/slot_<order>.json (rollout_record): order, bundle, IC,
alias, the sealed checkpoint digest, session id, UTC start and end, the lerobot exit code, the
slot's rollout sidecar (KedalionGuarded's sidecar/rollout_<k>.jsonl) with its SHA-256, the
hottest follower Present_Temperature in it, its HOLD, PARK, READ_FAIL and e-stop flags, and the rig
calibration hash (the canonical digest of the committed calibration/manifest.json, which the
per-session register read-back S7-01 ties to the servos, Table 8d guard 7). After grading,
write_eval_bundle joins those records with grades.jsonl (one reconciled grade per slot: order,
alias, success, intervened, fault, timed_out, duration_s, grader) into session.json,
eval_spec.json, rollouts.jsonl, aa_block.jsonl and a hash-chained steps.jsonl naming every
input, sealed by G2's seal_bundle with G3's evaluate_post_session.

Mapping (appendix Table 7d): success = the graded rubric outcome; hard_intervention = graded
intervened. A graded fault, a nonzero exit code or a HOLD, PARK, READ_FAIL or
TORQUE_OFF_E_STOP_ACTIVE flag in the rollout sidecar sets fault_terminated. The field
duration_s records the graded time to completion (the episode length when not completed), which must
agree with the grader's timed_out against the spec's timeout; seed = the launch plan's
schedule_seed (a hardware rollout has no environment seed). A/A rows carry the counted success
and map the two aliases, sorted, to AA_1 and AA_2 (Table 7b).

`uv run python -m kedalion.bringup.eval_bundle --session-id ID --spec experiments/<id>.json
 --evidence-dir E --grades G --aa-evidence-dir E2 --aa-grades G2 --sessions-dir S --bundle-dir B`
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from kedalion.bringup import rollout_journal
from kedalion.bringup.evaluation import hw_session_failure, schedule_failures
from kedalion.bringup.gate1_sidecar import TEMPERATURE
from kedalion.bringup.grade_seal import GRADES_DIR, UNBLINDING, utc_instant, verify_grade_seals
from kedalion.bringup.runtime_features import read_worker_features
from kedalion.evidence.canonical import (
    canonical_digest,
    canonical_json_bytes,
    sha256_hex,
    strict_json_loads,
)
from kedalion.evidence.provenance import seal_hardware_bundle
from kedalion.experiments.decision import build_decision_record, claim_sentence
from kedalion.experiments.spec import (
    ExperimentSpec,
    FrozenSpecMismatch,
    check_frozen,
    load_spec,
    spec_file_bytes,
)
from kedalion.gates.episode_qa import EpisodeQAConfig
from kedalion.gates.gate2_thresholds import DEFAULT_THRESHOLDS_PATH, Gate2Thresholds
from kedalion.gates.post_session import GRADING_DIR, evaluate_post_session
from kedalion.stats import percentile_nearest_rank

ROLLOUTS = "rollouts"
SEALED = "assignment.sealed.json"
STOPS = frozenset({"PARK", "READ_FAIL", "TORQUE_OFF_E_STOP_ACTIVE"})
GRADING_LAYOUT_VERSION = 1  # Run 8 N3: session.json grading_layout; absent before Run 8


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def rig_calibration_hash(root: Path, *, validate=False) -> str:
    """Canonical digest of the committed calibration snapshot (block1_hw snapshot, Task 7.21)."""
    manifest = strict_json_loads((Path(root) / "calibration/manifest.json").read_bytes())
    if validate and (
        not isinstance(manifest, dict)
        or not manifest
        or any(
            digest is not None
            and not (isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest))
            for digest in manifest.values()
        )
    ):
        raise ValueError("invalid calibration manifest")
    return canonical_digest(manifest)


def next_rollout_sidecar(session_dir: Path) -> Path:
    """The file KedalionGuarded opens for the next rollout (Task 7.34: rollout_<k>.jsonl)."""
    folder = Path(session_dir) / "sidecar"
    k = len(list(folder.glob("rollout_*.jsonl"))) if folder.is_dir() else 0
    return folder / f"rollout_{k:06d}.jsonl"


TIMING_CLASSES = ("plain", "refill", "telemetry", "both")


def _latency_classes(samples: dict[str, list[int]]) -> dict[str, Any]:
    return {
        name: {
            "n": len(values),
            "latency_ns": values,
            "p50_ms": percentile_nearest_rank(values, 0.50) / 1e6 if values else None,
            "p99_ms": percentile_nearest_rank(values, 0.99) / 1e6 if values else None,
        }
        for name, values in samples.items()
    }


def rollout_timing(ticks: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """F-05, report-only: per-tick latency (t_loop_start to t_send_end, the same window as the
    v3 promotion sources) of one rollout's own sidecar, split by tick class: a refill request
    (PolicyFeed's refill_requested mark), a telemetry read, both, or neither. Every tick lands in
    exactly one class or one unknown reason; a missing sample is never imputed. The raw latencies
    are kept so a verifier can rederive the nearest-rank tails. No gate reads this."""
    latency: dict[str, list[int]] = {name: [] for name in TIMING_CLASSES}
    unknown = {"no_refill_mark": 0, "no_telemetry_field": 0, "no_timing": 0}
    arrival_classes = ("plain", "arrival", "poll", "both")
    arrival_latency: dict[str, list[int]] = {name: [] for name in arrival_classes}
    arrival_unknown = {"no_arrival_mark": 0, "no_poll_mark": 0, "no_timing": 0}
    for tick in ticks:
        start, end = tick.get("t_loop_start"), tick.get("t_send_end")
        refill = tick.get("refill_requested")
        if not all(type(v) is int for v in (start, end)) or end < start:
            unknown["no_timing"] += 1
            arrival_unknown["no_timing"] += 1
            continue
        arrival, poll = tick.get("chunk_arrived"), tick.get("poll_attempted")
        if not isinstance(arrival, bool):
            arrival_unknown["no_arrival_mark"] += 1
        elif not isinstance(poll, bool):
            arrival_unknown["no_poll_mark"] += 1
        else:
            arrival_latency[arrival_classes[arrival + 2 * poll]].append(end - start)
        if not isinstance(refill, bool):
            unknown["no_refill_mark"] += 1
        elif "telemetry" not in tick:
            unknown["no_telemetry_field"] += 1
        else:
            telemetry = tick["telemetry"] is not None
            name = ("plain", "refill", "telemetry", "both")[refill + 2 * telemetry]
            latency[name].append(end - start)
    return {
        "report_only": True,
        "window": "t_loop_start..t_send_end",
        "percentile_method": "nearest-rank",
        "ticks": len(ticks),
        "unknown": unknown,
        "classes": _latency_classes(latency),
        "arrival": {"unknown": arrival_unknown, "classes": _latency_classes(arrival_latency)},
    }


TIMING_SOURCES = (
    "OBSERVED",
    "LEGACY_CACHED",
    rollout_journal.SOURCE,
)  # Run 8 N6; None when no sidecar was written


def timing_observations(ticks: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Run 8 N6: the minimal per-tick inputs rollout_timing classifies, one row per sidecar tick
    in order. A field the tick lacks stays absent (telemetry) or None (timing, refill mark), and
    a telemetry reading becomes True, so rollout_timing over these rows equals rollout_timing
    over the ticks themselves while the latency report keeps no temperature or action values."""
    rows = []
    for tick in ticks:
        row: dict[str, Any] = {
            key: tick.get(key) if type(tick.get(key)) is int else None
            for key in ("t_loop_start", "t_send_end")
        }
        refill = tick.get("refill_requested")
        row["refill_requested"] = refill if isinstance(refill, bool) else None
        if "telemetry" in tick:
            row["telemetry"] = True if tick["telemetry"] is not None else None
        for field in ("chunk_arrived", "poll_attempted"):
            if field in tick:
                value = tick[field]
                row[field] = value if isinstance(value, bool) else None
        rows.append(row)
    return rows


def _sidecar_ticks(data: bytes) -> list[dict[str, Any]]:
    return [json.loads(line) for line in data.decode("utf-8").splitlines()]


def _journal_observations(raw, transitions, sidecar_name, observed_through_ns=None):
    match = re.fullmatch(r"rollout_([0-9]+)\.jsonl", sidecar_name or "")
    expected_episode = int(match[1]) if match else None
    rows, journal = rollout_journal.normalize(
        raw, transitions, expected_episode=expected_episode, observed_through_ns=observed_through_ns
    )
    if journal and (match is None or sidecar_name != f"rollout_{expected_episode:06d}.jsonl"):
        raise ValueError("sparse journal needs its rollout sidecar identity")
    return normalized_timing_observations(rows, journal), journal


def normalized_timing_observations(rows, journal):
    """Project normalized source rows into the timing observations written by the launcher."""
    observations = timing_observations(rows)
    if journal:
        for row, obs in zip(rows, observations, strict=True):
            for marker in (
                rollout_journal.MARK,
                rollout_journal.TERMINAL_MARK,
                rollout_journal.STATE_EVIDENCE,
            ):
                if marker in row:
                    obs[marker] = row[marker]
    return observations


def timing_failures(
    record: Mapping[str, Any],
    sidecar_bytes: bytes | None = None,
    transitions_bytes: bytes | None = None,
) -> list[str]:
    """Run 8 N6: does a launcher record's cached timing follow from its claimed observations?

    A record (or rollout_timing.jsonl row) with `timing_source` OBSERVED must hold the retained
    observations, and its cached timing must equal rollout_timing recomputed over them (classes,
    denominators, unknown reasons and nearest-rank tails). Given the sidecar bytes, they must
    match the named SHA-256 and give exactly those observations. A record without a timing
    source is legacy (pre-N6): its cached timing cannot be rederived and is not checked here."""
    source, timing = record.get("timing_source"), record.get("timing")
    observations = record.get("timing_observations")
    if source is None and observations is None:
        if sidecar_bytes is not None and record.get("sidecar_sha256") != sha256_hex(sidecar_bytes):
            return ["sidecar bytes differ from the recorded sidecar SHA-256"]
        return []
    failures = []
    if source not in ("OBSERVED", rollout_journal.SOURCE) or not isinstance(observations, list):
        return [f"timing source {source!r} without retained observations"]
    try:
        derived = rollout_timing(observations)
        if source == rollout_journal.SOURCE:
            journal = rollout_journal.journal_counts(observations)
            transition_digest = record.get("transitions_sha256")
            horizon = record.get("transitions_observed_through_ns")
            if horizon is not None and (
                type(horizon) is not int or horizon < 0 or transition_digest is None
            ):
                return ["invalid worker transition observation horizon"]
            allowed_state_sources = {"no_transition_source"}
            if transition_digest is not None:
                allowed_state_sources = {"verified"}
                if horizon is None:
                    allowed_state_sources.add("insufficient_transition_coverage")
            for obs in observations:
                if rollout_journal.STATE_EVIDENCE in obs and (
                    obs[rollout_journal.STATE_EVIDENCE] not in allowed_state_sources
                ):
                    return ["terminal state evidence conflicts with transition source"]
            if journal["unverified"].get("no_transition_source"):
                if transition_digest is not None:
                    return ["unverified resend conflicts with bound transitions"]
            elif (
                journal["verified_hold_resends"]
                or journal["unverified"]
                or transition_digest is not None
            ) and (
                not isinstance(transition_digest, str)
                or not re.fullmatch(r"[0-9a-f]{64}", transition_digest)
            ):
                return ["normalized timing lacks a valid transition source digest"]
            derived["rollout_journal"] = journal
    except (AttributeError, TypeError, ValueError):
        return ["retained timing observations are not tick rows"]
    # N6 observed records carried neither the arrival view nor either of its markers.
    if (
        isinstance(timing, dict)
        and "arrival" not in timing
        and all(
            "chunk_arrived" not in tick and "poll_attempted" not in tick for tick in observations
        )
    ):
        derived.pop("arrival")
    if canonical_json_bytes(timing) != canonical_json_bytes(derived):
        failures.append("cached timing differs from a recomputation over its observations")
    if sidecar_bytes is not None:
        if record.get("sidecar_sha256") != sha256_hex(sidecar_bytes):
            failures.append("sidecar bytes differ from the recorded sidecar SHA-256")
        else:
            raw = _sidecar_ticks(sidecar_bytes)
            if source == rollout_journal.SOURCE:
                actual_transition_digest = (
                    sha256_hex(transitions_bytes) if transitions_bytes is not None else None
                )
                if record.get("transitions_sha256") != actual_transition_digest:
                    return ["transition bytes differ from the recorded transition SHA-256"]
                try:
                    observed, _ = _journal_observations(
                        raw,
                        transitions_bytes,
                        record.get("sidecar"),
                        record.get("transitions_observed_through_ns"),
                    )
                    # Earlier normalized records predate explicit terminal state coverage.
                    # The source check above still applies when original bytes are supplied.
                    if not any(rollout_journal.STATE_EVIDENCE in obs for obs in observations):
                        for obs in observed:
                            obs.pop(rollout_journal.STATE_EVIDENCE, None)
                except (ValueError, TypeError, KeyError) as e:
                    return [f"invalid sparse timing source: {e}"]
            else:
                observed = timing_observations(raw)
            if canonical_json_bytes(observed) != canonical_json_bytes(observations):
                failures.append("retained timing observations differ from the named sidecar")
    return failures


def verify_bundle_timing(bundle_dir: Path) -> dict[str, Any]:
    """Run 8 N6, standalone and report-only: rederive every rollout_timing.jsonl row of a bundle
    from its retained observations. Counts rows rederived, legacy cached (not rederivable) and
    absent (no sidecar), and lists each row whose cached timing does not follow."""
    report: dict[str, Any] = {"rederived": 0, "legacy_cached": 0, "absent": 0, "failures": []}
    path = Path(bundle_dir) / "rollout_timing.jsonl"
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        source = row.get("timing_source")
        observations = row.get("timing_observations")
        if source == "LEGACY_CACHED" and observations is None and row.get("timing") is not None:
            report["legacy_cached"] += 1
            continue
        if source is None and row.get("timing") is None and observations is None:
            report["absent"] += 1
            continue
        failures = timing_failures(row) if source is not None else ["no timing source"]
        if failures:
            report["failures"].append(f"{row['block']}/slot_{row['order']:03d}: {failures[0]}")
        else:
            report["rederived"] += 1
    return report


def rollout_record(
    root: Path,
    slot: Mapping[str, Any],
    checkpoint_sha256: str,
    session_id: str,
    started_at_utc: str,
    exit_code: int,
    sidecar: Path,
    *,
    transition_capture=None,
) -> dict[str, Any]:
    """The launcher's record of one slot, written after the rollout driver returns."""
    temps: list[float] = []
    holds: set[str] = set()
    streaming = clamped_ticks = 0
    present = Path(sidecar).is_file()
    ticks: list[dict[str, Any]] = []
    data = Path(sidecar).read_bytes() if present else b""  # one read: digest and timing agree
    if present:
        for tick in _sidecar_ticks(data):
            ticks.append(tick)
            flags = tick.get("flags", [])
            stopped = any(f.startswith("HOLD_") or f in STOPS or f == "NO_ACTION" for f in flags)
            if tick.get("a_raw") and tick.get("t_send_end") is not None and not stopped:
                streaming += 1
                clamped_ticks += "SLEW_CLAMP" in flags
            reading = (tick.get("telemetry") or {}).get(TEMPERATURE)
            if isinstance(reading, Mapping):
                temps += [float(value) for value in reading.values()]
            holds.update(f for f in tick.get("flags", []) if f.startswith("HOLD_") or f in STOPS)
    rate = clamped_ticks / streaming if streaming else None
    cfg = EpisodeQAConfig.from_yaml(Path(root) / "configs/gates/episode_qa.yaml")
    transitions = Path(sidecar).parent.parent / "transitions" / Path(sidecar).name
    admitted = transition_capture is not None and transition_capture["status"] == "observed"
    edge_bytes = transitions.read_bytes() if admitted and transitions.is_file() else None
    horizon = None
    if admitted:
        if (
            edge_bytes is None
            or transition_capture["sha256"] != sha256_hex(edge_bytes)
            or transition_capture["path"] != f"transitions/{transitions.name}"
        ):
            raise ValueError("worker transition capture differs from the launcher journal")
        horizon = transition_capture.get("observed_through_ns")
    observations, journal = _journal_observations(ticks, edge_bytes, Path(sidecar).name, horizon)
    timing = rollout_timing(observations) if present else None
    if journal:
        timing["rollout_journal"] = journal
    warnings = None
    if edge_bytes is not None:
        warnings = sum(
            row.get("event") == "CLAMP_COUNTER" and row.get("accepted") is True
            for row in (json.loads(line) for line in edge_bytes.splitlines())
        )
    return {
        **read_worker_features(sidecar),
        "clamp_rate": rate,
        "clamped": rate > cfg.clamp_rate_max if rate is not None else None,
        "soft_clamp_warnings": warnings,
        **({"transitions_observed_through_ns": horizon} if horizon is not None else {}),
        "transitions": transitions.name if edge_bytes is not None else None,
        "transitions_sha256": sha256_hex(edge_bytes) if edge_bytes is not None else None,
        "order": slot["order"],
        "bundle": slot["bundle"],
        "ic_id": slot["ic_id"],
        "alias": slot["alias"],
        "checkpoint_sha256": checkpoint_sha256,
        "session_id": session_id,
        "started_at_utc": started_at_utc,
        "ended_at_utc": utc_now(),
        "exit_code": exit_code,
        "sidecar": Path(sidecar).name if present else None,
        "sidecar_sha256": sha256_hex(data) if present else None,
        "max_motor_temp_c": max(temps) if temps else None,
        "hold_flags": sorted(holds),
        "calibration_hash": rig_calibration_hash(root),
        "timing": timing,  # F-05, report-only
        # Run 8 N6: the observations the timing was derived from, so it can be rederived.
        "timing_source": rollout_journal.SOURCE if journal else "OBSERVED" if present else None,
        "timing_observations": observations if present else None,
    }


def write_rollout_record(evidence_dir: Path, record: Mapping[str, Any]) -> Path:
    path = Path(evidence_dir) / ROLLOUTS / f"slot_{record['order']:03d}.json"
    path.parent.mkdir(exist_ok=True)
    with path.open("xb") as handle:  # one record per slot, never overwritten
        handle.write(canonical_json_bytes(dict(record)) + b"\n")
    return path


def _read(path: Path) -> Any:
    return json.loads(Path(path).read_bytes())


def _joined(evidence_dir: Path, grades_path: Path) -> list[tuple[dict, dict, dict]]:
    """(slot, launcher record, grade) for every scheduled slot, in launch order."""
    grades = [json.loads(line) for line in Path(grades_path).read_text().splitlines()]
    by_order = {grade["order"]: grade for grade in grades}
    if len(by_order) != len(grades):
        raise ValueError(f"{grades_path}: more than one grade for a slot")
    joined = []
    previous_start = None
    for slot in _read(Path(evidence_dir) / "schedule.json"):
        record_path = Path(evidence_dir) / ROLLOUTS / f"slot_{slot['order']:03d}.json"
        grade = by_order.get(slot["order"])
        if not record_path.is_file() or grade is None:
            raise ValueError(f"slot {slot['order']:03d}: launcher record or grade missing")
        record = _read(record_path)
        if (record["order"], record["ic_id"]) != (slot["order"], slot["ic_id"]):
            raise ValueError(f"slot {slot['order']:03d}: launcher record is another slot's")
        start = utc_instant(record.get("started_at_utc"))
        if start is None:
            raise ValueError(f"slot {slot['order']:03d}: invalid start timestamp")
        if previous_start is not None and start < previous_start:
            raise ValueError(f"slot {slot['order']:03d}: started before the slot preceding it")
        if grade["alias"] != slot["alias"] or record["alias"] != slot["alias"]:
            raise ValueError(f"slot {slot['order']:03d}: alias differs from the schedule")
        previous_start = start
        joined.append((slot, record, grade))
    return joined


def rollout_fault(record: Mapping[str, Any], grade: Mapping[str, Any]) -> bool:
    """Combine grader and launcher faults, requiring both launcher fields even on a fault."""
    exit_code, hold_flags = record["exit_code"], record["hold_flags"]
    return bool(grade["fault"] or exit_code != 0 or hold_flags)


def rollout_rows(
    evidence_dir: Path, grades_path: Path, spec: ExperimentSpec
) -> list[dict[str, Any]]:
    """G3 RolloutRecord rows of one evaluation block."""
    plan = _read(Path(evidence_dir) / "plan.json")
    rows = []
    for ix, (slot, record, grade) in enumerate(_joined(evidence_dir, grades_path)):
        if record["max_motor_temp_c"] is None:
            raise ValueError(f"slot {slot['order']:03d}: no Present_Temperature in its sidecar")
        if (grade["duration_s"] > spec.timeout_s) != grade["timed_out"]:
            raise ValueError(
                f"slot {slot['order']:03d}: timed_out disagrees with duration_s against the "
                f"{spec.timeout_s} s timeout"
            )
        rows.append(
            {
                "episode_ix": ix,
                "seed": plan["schedule_seed"],
                "condition": plan["condition"],
                "ic_id": slot["ic_id"],
                "alias": slot["alias"],
                "checkpoint_digest": record["checkpoint_sha256"],
                "started_at_utc": record["started_at_utc"],
                "duration_s": float(grade["duration_s"]),
                "success": grade["success"],
                "hard_intervention": grade["intervened"],
                "fault_terminated": rollout_fault(record, grade),
                "max_motor_temp_c": float(record["max_motor_temp_c"]),
                "calibration_hash": record["calibration_hash"],
                **{key: record[key] for key in ("clamp_rate", "clamped", "soft_clamp_warnings")},
            }
        )
    return rows


def aa_rows(evidence_dir: Path, grades_path: Path) -> list[dict[str, Any]]:
    """G3 AARecord rows of an A/A block: one checkpoint under two aliases."""
    sealed = _read(Path(evidence_dir) / SEALED)
    aliases = sorted(sealed)
    if len(aliases) != 2 or len({sealed[alias]["sha256"] for alias in aliases}) != 1:
        raise ValueError(f"{evidence_dir}: an A/A plan lists one checkpoint under two aliases")
    names = dict(zip(aliases, ("AA_1", "AA_2"), strict=True))
    return [
        {
            "alias": names[slot["alias"]],
            "ic_id": slot["ic_id"],
            "checkpoint_digest": record["checkpoint_sha256"],
            "started_at_utc": record["started_at_utc"],
            "success": bool(
                grade["success"]
                and not (grade["intervened"] or grade["timed_out"] or rollout_fault(record, grade))
            ),
        }
        for slot, record, grade in _joined(evidence_dir, grades_path)
    ]


def _inputs(evidence_dir: Path, grades_path: Path, block: str) -> list[dict[str, Any]]:
    paths = [Path(evidence_dir) / name for name in ("plan.json", SEALED, "schedule.json")]
    paths += sorted((Path(evidence_dir) / ROLLOUTS).glob("slot_*.json"))
    for suffix in ("attempt", "armed", "provenance"):  # Run 8 N5: attempts, when recorded
        paths += sorted((Path(evidence_dir) / "logs").glob(f"slot_*.{suffix}.json"))
    # F-06: per-grader grade seals and the unblinding record, when the block has them.
    paths += sorted((Path(evidence_dir) / GRADES_DIR).glob("*.json"))
    paths += [p for p in (Path(evidence_dir) / UNBLINDING,) if p.is_file()]
    steps = [
        {"step": "input", "block": block, "file": f"{path.parent.name}/{path.name}"}
        | {"sha256": sha256_hex(path.read_bytes())}
        for path in paths
    ]
    for path in sorted((Path(evidence_dir) / ROLLOUTS).glob("slot_*.json")):
        record = _read(path)
        if record.get("transitions_sha256") is not None:
            steps.append(
                {
                    "step": "input",
                    "block": block,
                    "slot": record["order"],
                    "file": f"transitions/{record['transitions']}",
                    "sha256": record["transitions_sha256"],
                }
            )
    grades = sha256_hex(Path(grades_path).read_bytes())
    return [*steps, {"step": "input", "block": block, "file": "grades.jsonl", "sha256": grades}]


def _retain_grading(
    bundle_dir: Path, block: str, evidence_dir: Path, grades_path: Path
) -> list[dict[str, Any]]:
    """Run 8 N3: copy one block's grading proof into grading/<block>/ (post_session's layout)
    and return a `retained` step binding each copy's SHA-256, so an offline verifier holding
    only the bundle can rederive the seal checks. Absent seals stay absent (LEGACY_UNSEALED)."""
    evidence_dir = Path(evidence_dir)
    sources = {"schedule.json": evidence_dir / "schedule.json", "grades.jsonl": Path(grades_path)}
    for path in sorted((evidence_dir / GRADES_DIR).glob("*.json")):
        sources[f"{GRADES_DIR}/{path.name}"] = path
    if (evidence_dir / UNBLINDING).is_file():
        sources[UNBLINDING] = evidence_dir / UNBLINDING
    steps = []
    for name, source in sources.items():
        target = bundle_dir / GRADING_DIR / block / name
        target.parent.mkdir(parents=True, exist_ok=True)
        content = source.read_bytes()
        target.write_bytes(content)
        relative = target.relative_to(bundle_dir).as_posix()
        steps.append(
            {
                "step": "retained",
                "block": block,
                "retained": relative,
                "sha256": sha256_hex(content),
            }
        )
    return steps


def _write_jsonl(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    path.write_bytes(b"".join(canonical_json_bytes(dict(row)) + b"\n" for row in rows))


def _provenance_packets(evidence_dir: Path, aa_evidence_dir: Path) -> dict:
    """Join execution packets to their launcher records, at launch time rather than assembly."""
    packets = {}
    for block, folder in (("evaluation", evidence_dir), ("aa", aa_evidence_dir)):
        folder = Path(folder)
        for slot in _read(folder / "schedule.json"):
            name = f"slot_{slot['order']:03d}"
            try:
                record = _read(folder / ROLLOUTS / f"{name}.json")
                armed = _read(folder / "logs" / f"{name}.armed.json")
                packet = _read(folder / "logs" / f"{name}.provenance.json")
                scope = armed["scope"]
                matches = (
                    packet["session_id"] == record["session_id"] == armed["session_id"]
                    and packet["authorization"] == armed["authorization"]
                    and record["order"] == armed["slot"] == slot["order"]
                    and record["ic_id"] == scope["ic_id"] == slot["ic_id"]
                    and scope["checkpoint_digest"] == record["checkpoint_sha256"]
                )
                failure = hw_session_failure(
                    packet["authorization"],
                    checkpoint_digest=record["checkpoint_sha256"],
                    task=scope["task"],
                    ic_id=slot["ic_id"],
                    supervising_human=scope["supervising_human"],
                    now=datetime.fromisoformat(record["started_at_utc"]),
                )
                if not matches or failure:
                    raise ValueError("execution packet does not cover its launch")
            except (OSError, TypeError, ValueError, KeyError) as error:
                raise ValueError(f"{block}/{name}: provenance differs from its launch") from error
            packets[f"{block}/{name}"] = packet
    return packets


def _timing_provenance(record: Mapping[str, Any]) -> dict[str, Any]:
    """Run 8 N6: a pre-N6 record's cached timing is carried as LEGACY_CACHED (not rederivable);
    a new record carries its observations; no cached timing stays None, never an observation."""
    if record.get("timing_source") is not None:
        result = {key: record[key] for key in ("timing_source", "timing_observations")}
        if record["timing_source"] == rollout_journal.SOURCE:
            result["transitions_sha256"] = record["transitions_sha256"]
            if "transitions_observed_through_ns" in record:
                result["transitions_observed_through_ns"] = record[
                    "transitions_observed_through_ns"
                ]
        return result
    source = "LEGACY_CACHED" if record.get("timing") is not None else None
    return {"timing_source": source, "timing_observations": None}


def timing_projection(record):
    return (
        {key: record.get(key) for key in ("sidecar", "sidecar_sha256", "timing")}
        | _timing_provenance(record)
        | {"execution_receipt_sha256": record.get("execution_receipt_sha256")}
    )


def _observed_sidecar(record: Mapping[str, Any], sessions_dir: Path) -> bytes | None:
    """Locate the launcher's source using the hardware session id and rollout filename."""
    if record.get("timing_source") not in ("OBSERVED", rollout_journal.SOURCE):
        return None
    session, filename = record.get("session_id"), record.get("sidecar")
    if (
        not isinstance(session, str)
        or not session
        or Path(session).name != session
        or session in (".", "..")
        or not isinstance(filename, str)
        or not re.fullmatch(r"rollout_[0-9]+\.jsonl", filename)
    ):
        raise ValueError("invalid timing source session or rollout filename")
    base = sessions_dir.resolve()
    path = base / session / "sidecar" / filename
    if path.resolve() != path:
        raise ValueError("timing source must be a file in the named session")
    return path.read_bytes()


def _observed_resend_log(record, sessions_dir):
    if (
        record.get("timing_source") != rollout_journal.SOURCE
        or record.get("transitions_sha256") is None
    ):
        return None
    if not re.fullmatch(r"rollout_[0-9]+\.jsonl", str(record.get("transitions"))) or record.get(
        "transitions"
    ) != record.get("sidecar"):
        raise ValueError("companion transition log differs from rollout sidecar name")
    directory = sessions_dir.resolve() / record["session_id"] / "transitions"
    path = directory / record["transitions"]
    if path.resolve() != path:
        raise ValueError("transition source redirects outside its session")
    return path.read_bytes()


def write_eval_bundle(
    bundle_dir: Path,
    *,
    session_id: str,
    spec_path: Path,
    evidence_dir: Path,
    grades_path: Path,
    aa_evidence_dir: Path,
    aa_grades_path: Path,
    thresholds: Gate2Thresholds,
    sessions_dir: Path = Path("sessions"),
) -> dict[str, Any]:
    """Write and seal the EVAL_ROLLOUT bundle; returns the stored post-session verdict."""
    spec = load_spec(spec_path)
    check_frozen(spec, spec_path)  # the frozen file holds exactly this spec's canonical bytes
    statuses = {}
    timing_rows = []
    for block, folder, grades in (
        ("evaluation", evidence_dir, grades_path),
        ("aa", aa_evidence_dir, aa_grades_path),
    ):
        report = verify_grade_seals(folder, grades)  # F-06; LEGACY_UNSEALED reads as before
        if report.status == "INVALID":
            raise ValueError(f"{folder}: grade seals invalid: {'; '.join(report.failures)}")
        statuses[block] = report.status
        folder = Path(folder)  # Run 8 N5: a swapped, truncated or extended block is refused
        failures = schedule_failures(
            _read(folder / "plan.json"), _read(folder / SEALED), _read(folder / "schedule.json")
        )
        if failures:
            raise ValueError(f"{block} block: {'; '.join(failures)}")
        for slot, record, _ in _joined(folder, grades):  # Run 8 N6: cached timing follows
            label = f"{block}/slot_{slot['order']:03d}"
            try:
                timing = timing_failures(
                    record,
                    _observed_sidecar(record, sessions_dir),
                    _observed_resend_log(record, sessions_dir),
                )
            except (OSError, TypeError, AttributeError, ValueError) as error:
                raise ValueError(f"{label}: timing source unreadable: {error}") from error
            if timing:
                raise ValueError(f"{label}: timing: {timing[0]}")
            timing_rows.append({"block": block, "order": slot["order"]} | timing_projection(record))
    rollouts = rollout_rows(evidence_dir, grades_path, spec)
    aa_block = aa_rows(aa_evidence_dir, aa_grades_path)
    packets = _provenance_packets(evidence_dir, aa_evidence_dir)
    from kedalion.bringup.execution_bundle import staged_bundle_with_execution

    destination = Path(bundle_dir)
    blocks = {"evaluation": Path(evidence_dir), "aa": Path(aa_evidence_dir)}
    with staged_bundle_with_execution(destination, blocks, sessions_dir) as (bundle_dir, execution):
        session = {
            "kind": "EVAL_ROLLOUT",
            "session_id": session_id,
            "spec_digest": spec.digest(),
            "gate_thresholds_digest": thresholds.digest(),
            "grading_layout": {"version": GRADING_LAYOUT_VERSION, "blocks": statuses},
        }
        (bundle_dir / "session.json").write_bytes(canonical_json_bytes(session) + b"\n")
        retained = [
            execution,
            *_retain_grading(bundle_dir, "evaluation", evidence_dir, grades_path),
            *_retain_grading(bundle_dir, "aa", aa_evidence_dir, aa_grades_path),
        ]
        (bundle_dir / "eval_spec.json").write_bytes(spec_file_bytes(spec))
        _write_jsonl(bundle_dir / "rollouts.jsonl", rollouts)
        _write_jsonl(bundle_dir / "aa_block.jsonl", aa_block)
        _write_jsonl(  # F-05: report-only; not a POST_SESSION_FILES input, sealed with the bundle
            bundle_dir / "rollout_timing.jsonl",
            timing_rows,
        )
        spec_sha256 = sha256_hex(Path(spec_path).read_bytes())
        steps = [
            {"step": "input", "block": "spec", "file": Path(spec_path).name, "sha256": spec_sha256},
            *_inputs(evidence_dir, grades_path, "evaluation"),
            *_inputs(aa_evidence_dir, aa_grades_path, "aa"),
            *retained,
        ]
        result = seal_hardware_bundle(
            bundle_dir,
            lambda d: evaluate_post_session(d, thresholds).to_json_dict(),
            steps,
            packets,
        )
        decision = build_decision_record(
            spec,
            evaluate_post_session(bundle_dir, thresholds),
            sha256_hex((bundle_dir / "manifest.json").read_bytes()),
        )
    claim = claim_sentence(decision) if decision.primary is not None else None
    (destination.parent / f"{destination.name}.decision.json").write_bytes(
        canonical_json_bytes({"record": decision.model_dump(mode="json"), "claim": claim}) + b"\n"
    )
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="eval_bundle")
    for flag in ("--session-id", "--spec", "--evidence-dir", "--grades", "--bundle-dir"):
        parser.add_argument(flag, required=True)
    parser.add_argument("--aa-evidence-dir", required=True)
    parser.add_argument("--aa-grades", required=True)
    parser.add_argument(
        "--sessions-dir", type=Path, help="Parent directory of the hardware sessions"
    )
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    root = Path(args.root)
    try:
        verdict = write_eval_bundle(
            Path(args.bundle_dir),
            session_id=args.session_id,
            spec_path=root / args.spec,
            evidence_dir=Path(args.evidence_dir),
            grades_path=Path(args.grades),
            aa_evidence_dir=Path(args.aa_evidence_dir),
            aa_grades_path=Path(args.aa_grades),
            thresholds=Gate2Thresholds.from_yaml(root / DEFAULT_THRESHOLDS_PATH),
            sessions_dir=args.sessions_dir or root / "sessions",
        )
    except (OSError, ValueError, KeyError, FrozenSpecMismatch) as error:
        print(f"eval_bundle: {error}")
        return 2
    print(json.dumps({k: verdict[k] for k in ("verdict", "driving_finding")}))
    print(f"sealed {Path(args.bundle_dir) / 'verdict.json'}")
    return 0 if verdict["verdict"] == "PROVEN" else 1


if __name__ == "__main__":
    raise SystemExit(main())
