"""Blinded evaluation launcher (appendix Table 7c) for the A/A pilot and Stage A.

  schedule  --plan P --evidence-dir E      seal the alias assignment, print the alias schedule
  run       --evidence-dir E --slot K ...  launch one supervised rollout, output to a log only
  seal-grades --evidence-dir E --grader-id ID --grades G   one grader's grades, before unblinding
  summarize --evidence-dir E --grades G    unblind after grading, k/n + Wilson, exit record

The launch plan (JSON, written at preregistration next to the frozen ExperimentSpec) holds:
experiment_spec, experiment_spec_sha256, condition, task, ic_ids, n_per_alias, schedule_seed,
alias_seed, checkpoints [{path, sha256}], repo_id, dataset_root, fps, episode_time_s, criterion.
`run` refuses a plan whose seeds, realized IC order (condition schedule) or A/A ICs
(aa_schedule, when frozen) differ from that spec, and reserves each slot's single attempt.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import shlex
import shutil
import subprocess
import tempfile
import uuid
from contextlib import suppress
from pathlib import Path

from kedalion.bringup.commands import offline_env, rollout_command
from kedalion.bringup.config import Block1Config
from kedalion.bringup.eval_bundle import (
    ROLLOUTS,
    next_rollout_sidecar,
    rig_calibration_hash,
    rollout_fault,
    rollout_record,
    utc_now,
    write_rollout_record,
)
from kedalion.bringup.evaluation import (
    LAUNCHER_GUARDS,
    Outcome,
    arming_failures,
    derive_schedule,
    launch_binding_failures,
    schedule_failures,
    stage_summary,
)
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.execution_bundle import require_gradeable_slot
from kedalion.bringup.grade_seal import (
    UNBLINDING,
    GradeSealError,
    parse_grade_rows,
    record_unblinding,
    seal_grades,
    unblinding_failures,
    verify_grade_seals,
)
from kedalion.bringup.shadow import checkpoint_sha256
from kedalion.bringup.storage import InsufficientCaptureSpace, require_capture_space
from kedalion.evidence.canonical import (
    canonical_json_bytes,
    canonical_json_line,
    sha256_hex,
    strict_json_loads,
)
from kedalion.exit_criteria import (
    ExitRecord,
    exit_record_path,
    load_exit_record,
    sha256sums_digest,
)
from kedalion.gates.gate2_thresholds import DEFAULT_THRESHOLDS_PATH, Gate2Thresholds
from kedalion.gates.promotion import evaluate_promotion

SEALED = "assignment.sealed.json"


def _write(path: Path, payload: object) -> None:
    path.write_bytes(canonical_json_bytes(payload) + b"\n")


def schedule(args: argparse.Namespace) -> int:
    evidence = Path(args.evidence_dir)
    try:
        plan = strict_json_loads(Path(args.plan).read_bytes())
        aliases, slots = derive_schedule(plan)
        paths = {c["sha256"]: c["path"] for c in plan["checkpoints"]}
        assignment = {a: {"sha256": d, "path": paths[d]} for a, d in aliases.items()}
        files = {
            "plan.json": canonical_json_line(plan),
            SEALED: canonical_json_line(assignment),
            "schedule.json": canonical_json_line([dataclasses.asdict(s) for s in slots]),
        }
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Schedule refused: {error}")
        return 2
    try:
        evidence.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=evidence.parent, prefix=f".{evidence.name}.") as tmp:
            staged = Path(tmp)
            for name, data in files.items():
                (staged / name).write_bytes(data)
            # POSIX rename can replace an existing empty directory. Reserve this name
            # exclusively, then publish all three files in one same-filesystem rename.
            evidence.mkdir()
            reservation = evidence.lstat()
            try:
                staged.rename(evidence)
            except BaseException:
                with suppress(OSError):
                    if os.path.samestat(evidence.lstat(), reservation):
                        evidence.rmdir()  # only our own empty reservation
                raise
    except FileExistsError:
        raise
    except OSError as error:
        print(f"Schedule publication refused: {error}")
        return 2
    for slot in slots:
        print(f"{slot.order:03d} bundle {slot.bundle:02d} {slot.ic_id} {slot.alias}")
    return 0


def _launch(command: list[str], log: Path) -> int:
    log.parent.mkdir(exist_ok=True)
    with log.open("w", encoding="utf-8") as handle:  # the driver's output names the checkpoint
        return subprocess.run(
            command,
            stdout=handle,
            stderr=subprocess.STDOUT,
            env=offline_env(os.environ),
            check=False,
        ).returncode


def _promotion_verdict(root: Path, bundle: Path, plan: dict, checkpoint_digest: str) -> str:
    """Table 8d guard 1: G3's promotion gate re-run on the stored bytes (never a copied verdict
    key), bound to this plan's one checkpoint digest; INVALID_EVIDENCE on any mismatch."""
    try:
        thresholds = Gate2Thresholds.from_yaml(root / DEFAULT_THRESHOLDS_PATH)
        result = evaluate_promotion(bundle, thresholds)
        bound = json.loads((bundle / "promotion.json").read_bytes())["checkpoint_digest"]
    except (OSError, ValueError, KeyError):
        return "INVALID_EVIDENCE"
    if {c["sha256"] for c in plan["checkpoints"]} != {bound} or checkpoint_digest != bound:
        return "INVALID_EVIDENCE"
    return str(result.verdict)


def _reserve_attempt(
    evidence: Path, slot: dict, args: argparse.Namespace, custody=None
) -> Path | None:
    """Run 8 N5: atomically reserve the slot's one launch attempt before arming. Any prior
    attempt (interrupted, still running or concurrent) refuses; nothing authorizes a replay."""
    path = evidence / "logs" / f"slot_{slot['order']:03d}.attempt.json"
    path.parent.mkdir(exist_ok=True)
    reservation = {
        "slot": slot["order"],
        "ic_id": slot["ic_id"],
        "alias": slot["alias"],
        "session_id": args.session_id,
        "supervising_human": args.supervising_human,
        "reserved_at_utc": utc_now(),
        "status": "RESERVED",
    }
    if custody is not None:
        reservation["execution_custody"] = custody
        reservation["execution_timing_version"] = 1
    if getattr(args, "observe_clock", False):
        reservation["clock_observation_requested"] = True
        reservation["clock_observation_id"] = uuid.uuid4().hex
    try:
        with path.open("xb") as handle:  # O_EXCL: one reservation per slot, across processes
            handle.write(canonical_json_bytes(reservation) + b"\n")
    except FileExistsError:
        try:
            status = json.loads(path.read_bytes()).get("status", "unreadable")
        except (OSError, ValueError, AttributeError):
            status = "unreadable"
        if status == "EVIDENCE_INVALID":
            print(f"NOT ARMED slot {slot['order']:03d} consumed; see {path}")
            return None
        print(
            f"NOT ARMED slot {slot['order']:03d} has an unresolved prior attempt (status "
            f"{status}); no automatic replay"
        )
        return None
    return path


def _resolve_attempt(path: Path, **outcome: object) -> None:
    """Record how the reserved attempt ended; the file is replaced atomically, never removed."""
    payload = json.loads(path.read_bytes()) | outcome | {"resolved_at_utc": utc_now()}
    if "execution_custody" in payload and "execution_receipt_sha256" not in payload:
        from kedalion.bringup.slot_custody import receipt_pin

        payload["execution_receipt_sha256"] = receipt_pin(
            path, payload["execution_custody"], payload["session_id"], payload["slot"]
        )
    if (
        payload.get("clock_observation_requested") is True
        and "clock_observation_sha256" not in payload
    ):
        from kedalion.bringup.slot_clock import receipt_digest

        payload["clock_observation_sha256"] = receipt_digest(
            path.parent / f"slot_{payload['slot']:03d}.clock.json", payload["clock_observation_id"]
        )
    scratch = path.with_name(path.name + ".tmp")
    scratch.write_bytes(canonical_json_bytes(payload) + b"\n")
    os.replace(scratch, path)


def _session_packet(session, session_id, authorization):
    """Read the scoped packet and a local change token for this launch only."""
    with (session / "provenance.json").open("rb") as source:
        packet = strict_json_loads(source.read())
        version = os.fstat(source.fileno())
    if (
        not isinstance(packet, dict)
        or packet.get("authorization") != authorization
        or packet.get("session_id") != session_id
        or not isinstance(packet.get("env"), dict)
        or not isinstance(packet.get("hardware_snapshot"), dict)
    ):
        raise ValueError(
            "captured provenance differs from the launch authorization/session or packet shape"
        )
    return packet, (version.st_dev, version.st_ino, version.st_mtime_ns)


def run_slot(args: argparse.Namespace, launch=_launch) -> int:
    root, evidence = Path(args.root), Path(args.evidence_dir)
    plan = json.loads((evidence / "plan.json").read_bytes())
    slot = json.loads((evidence / "schedule.json").read_bytes())[args.slot]
    # F-06: slots launch once each, in the frozen order; refuse before arming or motion.
    recorded = {int(p.stem[5:]) for p in (evidence / ROLLOUTS).glob("slot_*.json")}
    if recorded != set(range(slot["order"])):
        print(f"NOT ARMED slot {slot['order']:03d} is not the next slot in the frozen schedule")
        return 2
    checkpoint = json.loads((evidence / SEALED).read_bytes())[slot["alias"]]
    spec = json.loads((root / plan["experiment_spec"]).read_bytes())
    authorization = json.loads(Path(args.hw_session).read_bytes())
    failures = arming_failures(
        session_dir=Path(args.session_dir),
        session_id=args.session_id,
        promotion_verdict=_promotion_verdict(
            root, Path(args.promotion_verdict_file).parent, plan, checkpoint["sha256"]
        ),
        hw_session=authorization,
        cage_acceptance_root=root,
        spec_path=root / plan["experiment_spec"],
        spec_sha256=plan["experiment_spec_sha256"],
        checkpoint_digest=checkpoint["sha256"],
        task=spec.get("task", ""),
        ic_id=slot["ic_id"],
        supervising_human=args.supervising_human,
    )
    if spec.get("checkpoint_digest") != checkpoint["sha256"]:
        failures.append("selected checkpoint differs from the frozen ExperimentSpec")
    # Run 8 N5: the stored schedule is the plan's seeded draw and that draw is the frozen one.
    stored = json.loads((evidence / "schedule.json").read_bytes())
    failures += schedule_failures(plan, json.loads((evidence / SEALED).read_bytes()), stored)
    failures += launch_binding_failures(plan, (root / plan["experiment_spec"]).read_bytes())
    if failures:
        for failure in failures:
            print(f"NOT ARMED {failure}")
        return 2
    session = Path(args.session_dir)
    try:
        require_capture_space(Path(plan["dataset_root"]), plan["episode_time_s"], plan["fps"])
        require_capture_space(session, plan["episode_time_s"], plan["fps"], video=False)
        require_capture_space(evidence, plan["episode_time_s"], plan["fps"], video=False)
    except (InsufficientCaptureSpace, OSError, ValueError) as error:
        print(f"NOT ARMED capture space: {error}")
        return 2
    assigned = checkpoint
    try:  # Table 8d guard 1: the weights the policy process loads carry the sealed digest
        weights = checkpoint_sha256(Path(assigned["path"]))
    except OSError:  # a missing file is a mismatch; the path stays hidden (blinding)
        weights = None
    if weights != assigned["sha256"]:
        print("NOT ARMED the sealed checkpoint's model.safetensors differs from its sealed digest")
        return 2
    from kedalion.bringup.slot_custody import read_transition_capture, reserve

    try:
        calibration = rig_calibration_hash(root, validate=True)
        _, preflight_version = _session_packet(session, args.session_id, authorization)
    except (OSError, ValueError) as error:
        print(f"NOT ARMED launch inputs: {error}")
        return 2
    sidecar = next_rollout_sidecar(session)
    custody = reserve(session, sidecar)
    attempt = _reserve_attempt(evidence, slot, args, custody)
    if attempt is None:
        return 2
    armed = evidence / "logs" / f"slot_{slot['order']:03d}.armed.json"  # read by kedalion_guarded
    guards = dict.fromkeys(sorted(LAUNCHER_GUARDS), True)
    observation = (
        {"clock_observation_id": json.loads(attempt.read_bytes())["clock_observation_id"]}
        if getattr(args, "observe_clock", False)
        else {}
    )
    _write(
        armed,
        {
            "session_id": args.session_id,
            "slot": slot["order"],
            **observation,
            "execution_custody": custody,
            "guards": guards,
            "authorization": authorization,
            "scope": {
                "checkpoint_digest": checkpoint["sha256"],
                "task": spec["task"],
                "ic_id": slot["ic_id"],
                "supervising_human": args.supervising_human,
            },
        },
    )
    command = rollout_command(
        policy_path=checkpoint["path"],
        checkpoint_sha256=checkpoint["sha256"],
        repo_id=f"{plan['repo_id']}_{slot['order']:03d}",
        dataset_root=f"{plan['dataset_root']}/{slot['order']:03d}",
        task=plan["task"],
        fps=plan["fps"],
        episode_time_s=plan["episode_time_s"],
        session_args=[
            f"--session-dir={args.session_dir}",
            f"--session-id={args.session_id}",
            f"--supervising-human={args.supervising_human}",
            f"--armed-guards={armed}",
            *(["--observe-clock"] if getattr(args, "observe_clock", False) else []),
        ],
    )
    started = utc_now()
    print(f"slot {slot['order']:03d}: IC {slot['ic_id']} alias {slot['alias']} (log hidden)")
    try:
        code = launch(command, evidence / "logs" / f"slot_{slot['order']:03d}.log")
    except BaseException as error:  # the driver or operator stopped mid-launch: keep evidence
        _resolve_attempt(attempt, status="INTERRUPTED", error=type(error).__name__)
        raise
    _resolve_attempt(attempt, status="RETURNED", exit_code=code)
    receipt_pin = json.loads(attempt.read_bytes())["execution_receipt_sha256"]
    stage = "rollout_validation"
    try:
        record = rollout_record(
            root,
            slot,
            assigned["sha256"],
            args.session_id,
            started,
            code,
            sidecar,
            transition_capture=read_transition_capture(attempt, slot["order"], receipt_pin),
        )
        record["execution_receipt_sha256"] = receipt_pin
        if record["calibration_hash"] != calibration:
            raise ValueError("calibration manifest changed after launch preflight")
        stage = "provenance_validation"
        packet, worker_version = _session_packet(session, args.session_id, authorization)
        if worker_version == preflight_version:
            raise ValueError("worker did not refresh session provenance")
    except (OSError, ValueError, TypeError, AttributeError, KeyError) as error:
        _resolve_attempt(
            attempt,
            status="EVIDENCE_INVALID",
            error=type(error).__name__,
            error_message=str(error),
            stage=stage,
        )
        print(f"slot {slot['order']:03d} consumed; {stage} failed: {error}")
        print(f"Attempt retained at {attempt}. The frozen block is paused.")
        print(
            shlex.join(
                [
                    "python",
                    "-m",
                    "kedalion.bringup.execution_bundle",
                    "export-attempt",
                    str(evidence),
                    str(slot["order"]),
                    str(session.parent),
                    str(evidence.parent / f"{evidence.name}-slot_{slot['order']:03d}-export"),
                ]
            )
        )
        return 2
    _write(evidence / "logs" / f"slot_{slot['order']:03d}.provenance.json", packet)
    write_rollout_record(evidence, record)
    print(f"slot {slot['order']:03d} finished with exit code {code}")
    return code


def _require_gradeable_block(evidence: Path) -> None:
    try:
        plan = strict_json_loads((evidence / "plan.json").read_bytes())
        slots = strict_json_loads((evidence / "schedule.json").read_bytes())
        assignments = strict_json_loads((evidence / SEALED).read_bytes())
        failures = schedule_failures(plan, assignments, slots)
        if failures:
            raise ValueError(", ".join(failures))
        for slot in slots:
            require_gradeable_slot(evidence, slot, assignments[slot["alias"]]["sha256"])
    except (OSError, ValueError, AttributeError, KeyError, TypeError) as error:
        raise GradeSealError(str(error)) from error


def seal_grader(args: argparse.Namespace) -> int:
    """F-06: one grader's own per-slot grades, sealed before unblinding (grade_seal)."""
    try:  # Run 8 N4: strict rows (no duplicate keys, NaN or Infinity); refused, not raised
        rows = parse_grade_rows(Path(args.grades).read_bytes())
        _require_gradeable_block(Path(args.evidence_dir))
        path = seal_grades(Path(args.evidence_dir), args.grader_id, rows)
    except (OSError, GradeSealError) as error:
        print(f"NOT SEALED {error}")
        return 2
    print(f"sealed {path.parent.name}/{path.name} ({len(rows)} slots)")
    return 0


def _refuse(failures: list[str]) -> int:
    for failure in failures:
        print(f"NOT UNBLINDED {failure}")
    return 2


def _tree(folder: Path) -> dict[str, bytes]:
    return {
        p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()
    }


def _publish(archive: Path, payloads: dict[str, object]) -> bool:
    """Run 8 N1: seal into a staging directory, then rename it into place, so an interrupted
    publication never leaves a half-written archive. An existing archive is kept only when its
    bytes equal the rederived ones (True); otherwise nothing changes (False)."""
    staging = archive.parent / f".{archive.name}.staging"
    if staging.exists():
        shutil.rmtree(staging)  # an earlier interrupted attempt; never published
    try:
        seal_measurement(staging, payloads)
        if archive.exists():
            return _tree(archive) == _tree(staging)
        staging.rename(archive)
        return True
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def _bound_records(root: Path, criterion: str, digest: str) -> tuple[ExitRecord | None, bool]:
    """(current exit record bound to digest or None, whether a superseded one is bound to it)."""
    path = exit_record_path(root, criterion)
    current = load_exit_record(path) if path.is_file() else None
    superseded = path.parent / "superseded"
    earlier = any(
        json.loads(p.read_bytes()).get("sha256sums_digest") == digest
        for p in superseded.glob(f"{criterion}--*.json")
    )
    return (current if current and current.sha256sums_digest == digest else None), earlier


def summarize(args: argparse.Namespace) -> int:
    """Unblind and record k/n. Run 8 N1: grades are parsed and checked for coverage and seal
    consistency before the one-use unblinding record, which also binds the grades' SHA-256.
    A retry after unblinding must reuse those exact bytes; a repeat over a complete, identical
    publication prints ALREADY SUMMARIZED and writes nothing."""
    root, evidence = Path(args.root), Path(args.evidence_dir)
    try:
        content = Path(args.grades).read_bytes()
        grades = parse_grade_rows(content)
        _require_gradeable_block(evidence)
        failures = unblinding_failures(evidence, grades)
        outcomes = []
        for grade in grades:
            record = strict_json_loads(
                (evidence / ROLLOUTS / f"slot_{grade['order']:03d}.json").read_bytes()
            )
            outcomes.append(
                Outcome(
                    grade["order"],
                    grade["alias"],
                    grade["success"],
                    grade["intervened"],
                    rollout_fault(record, grade),
                    grade["timed_out"],
                )
            )
    except (OSError, ValueError, KeyError, TypeError, GradeSealError) as error:
        failures = [str(error)]
    if failures:
        return _refuse(failures)
    grades_sha256 = sha256_hex(content)
    archive = evidence.parent / f"{evidence.name}-sealed"
    if (evidence / UNBLINDING).exists():  # a retry or a repeat: no second unblinding time
        bound = json.loads((evidence / UNBLINDING).read_bytes()).get("reconciled_grades_sha256")
        if bound is None and (archive / "grades_sha256.json").is_file():  # pre-Run 8 record
            bound = json.loads((archive / "grades_sha256.json").read_bytes())["sha256"]
        if bound != grades_sha256:
            return _refuse([f"grades differ from (or were never bound by) {UNBLINDING}"])
    else:  # F-06: binds the grade seals present before the assignment opens
        record_unblinding(evidence, reconciled_grades_sha256=grades_sha256)
    report = verify_grade_seals(evidence, Path(args.grades))
    if report.status == "INVALID":
        return _refuse(report.failures)
    cfg = Block1Config.from_yaml(root / "configs/bringup/block1.yaml").stage_a
    plan = json.loads((evidence / "plan.json").read_bytes())
    sealed = json.loads((evidence / SEALED).read_bytes())
    summaries = {
        alias: stage_summary([o for o in outcomes if o.alias == alias], plan["n_per_alias"])
        | {"checkpoint_sha256": sealed[alias]["sha256"]}
        for alias in sorted(sealed)
    }
    payloads = {
        "plan.json": plan,
        "assignment.json": sealed,
        "schedule.json": json.loads((evidence / "schedule.json").read_bytes()),
        "grades.json": grades,
        "summary.json": summaries,
        "grades_sha256.json": {"sha256": grades_sha256},
    }
    if not _publish(archive, payloads):
        return _refuse([f"{archive.name} differs from the record rederived from these inputs"])
    current, superseded = _bound_records(root, plan["criterion"], sha256sums_digest(archive))
    if current is None and superseded:
        return _refuse([f"{archive.name} was already recorded and later superseded"])
    if current is not None and current.run_id != args.run_id:
        return _refuse([f"{archive.name} is already recorded under run id {current.run_id}"])
    for alias, summary in summaries.items():
        low, high = summary["wilson95"]
        print(
            f"{alias}: {summary['k']}/{summary['n']} (Wilson 95 % {low:.3f}-{high:.3f}), "
            f"{plan['condition']}, checkpoint {summary['checkpoint_sha256'][:12]}"
        )
    if plan["criterion"] == "block1-07-aa-floor":
        rates = [s["k"] / s["n"] for s in summaries.values()]
        fields = {
            "threshold": "TBD-measure",
            "comparator": "record",
            "unit": "rate difference",
            "label": "TBD-measure appendix Table 7b A/A noise floor",
            "measured_value": abs(rates[0] - rates[1]),
        }
    else:
        candidate = next(iter(summaries.values()))
        fields = {
            "threshold": float(cfg.stage_c_entry_k),
            "comparator": ">=",
            "unit": f"successes of {candidate['n']}",
            "label": "computed appendix Table 7e Stage C entry rule",
            "measured_value": float(candidate["k"]),
        }
    if current is not None:  # complete and identical: the earlier record stands unchanged
        path = exit_record_path(root, plan["criterion"])
        print(f"ALREADY SUMMARIZED {current.outcome} {path.relative_to(root).as_posix()}")
        return 0
    record, path = record_measurement(
        root, archive, criterion=plan["criterion"], run_id=args.run_id, **fields
    )
    print(f"{record.outcome} {path.relative_to(root).as_posix()}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="eval_cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("schedule")
    s.add_argument("--plan", required=True)
    s.add_argument("--evidence-dir", required=True)
    s.set_defaults(func=schedule)
    r = sub.add_parser("run")
    r.add_argument("--evidence-dir", required=True)
    r.add_argument("--slot", type=int, required=True)
    r.add_argument("--session-dir", required=True)
    r.add_argument("--session-id", required=True)
    r.add_argument("--supervising-human", required=True)
    r.add_argument(
        "--promotion-verdict-file", required=True, help="verdict.json of the Gate 2 bundle"
    )
    r.add_argument("--hw-session", required=True, help="HW_SESSION authorization JSON (Table 8f)")
    r.add_argument(
        "--observe-clock", action="store_true", help="record the worker clock observation"
    )
    r.add_argument("--root", default=".")
    r.set_defaults(func=run_slot)
    g = sub.add_parser("seal-grades")
    g.add_argument("--evidence-dir", required=True)
    g.add_argument("--grader-id", required=True, help="the grader's label, not a real name")
    g.add_argument("--grades", required=True, help="this grader's own JSONL, one row per slot")
    g.set_defaults(func=seal_grader)
    m = sub.add_parser("summarize")
    m.add_argument("--evidence-dir", required=True)
    m.add_argument("--grades", required=True)
    m.add_argument("--run-id", required=True)
    m.add_argument("--root", default=".")
    m.set_defaults(func=summarize)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
