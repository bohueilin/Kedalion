"""Export and verify optional, report-only per-attempt execution artifacts."""

from __future__ import annotations

import argparse
import json
import math
import os
import re
from contextlib import contextmanager, suppress
from pathlib import Path
from tempfile import TemporaryDirectory

from kedalion.bringup import rollout_journal
from kedalion.bringup.chunk_provenance import report_chunk_replay
from kedalion.bringup.slot_custody import _check_token, _fenced, _validated_receipt
from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads
from kedalion.evidence.hold_resend import observation_rows
from kedalion.safety.translog import verify_transition_bytes

INDEX = "execution/index.json"
SCHEMA = "kedalion.execution-archive.v1"
BLOCKS = ("evaluation", "aa")


def _sources(slot):
    if type(slot) is not int or slot < 0:
        raise ValueError("invalid execution slot")
    name = f"slot_{slot:03d}"
    return {
        "attempt.json": f"logs/{name}.attempt.json",
        "armed.json": f"logs/{name}.armed.json",
        "launcher.json": f"rollouts/{name}.json",
    }


def _members(folder):
    files = set()
    for path in folder.rglob("*"):
        if path.is_symlink():
            raise ValueError("redirected execution archive member")
        if path.is_file():
            files.add(path.relative_to(folder).as_posix())
        elif not path.is_dir():
            raise ValueError("invalid execution archive member")
    return files


def _current_outcome(attempt, launcher):
    status = attempt.get("status")
    if status == "RESERVED":
        if (
            launcher
            or {"execution_receipt_sha256", "exit_code", "error", "resolved_at_utc"}
            & attempt.keys()
        ):
            raise ValueError("unresolved reservation claims an outcome")
        return
    if "execution_receipt_sha256" not in attempt:
        raise ValueError("resolved attempt omits execution receipt status")
    if status == "INTERRUPTED":
        error = attempt.get("error")
        if launcher or "exit_code" in attempt or not isinstance(error, str) or not error.strip():
            raise ValueError("invalid interrupted attempt outcome")
    elif status == "EVIDENCE_INVALID":
        if (
            launcher
            or type(attempt.get("exit_code")) is not int
            or not isinstance(attempt.get("error"), str)
            or not attempt["error"].strip()
            or attempt.get("stage") not in ("rollout_validation", "provenance_validation")
        ):
            raise ValueError("invalid rejected evidence outcome")
    elif status == "RETURNED":
        code = attempt.get("exit_code")
        if "error" in attempt or type(code) is not int:
            raise ValueError("returned attempt lacks an integer exit code")
        if launcher and (
            type(launcher.get("exit_code")) is not int or launcher["exit_code"] != code
        ):
            raise ValueError("launcher and attempt outcomes differ")
    else:
        raise ValueError("unknown attempt outcome")


def _current_scope(attempt, armed, launcher):
    if not armed and attempt["status"] == "RESERVED":
        return
    scope = armed.get("scope")
    if not isinstance(scope, dict):
        raise ValueError("current attempt lacks its armed scope")
    if any(
        not isinstance(scope.get(key), str)
        or not scope[key].strip()
        or scope[key] != attempt.get(key)
        for key in ("ic_id", "supervising_human")
    ):
        raise ValueError("armed IC or supervising human differs from the attempt")
    digest = scope.get("checkpoint_digest")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("invalid armed checkpoint digest")
    if launcher and launcher.get("checkpoint_sha256") != digest:
        raise ValueError("armed checkpoint differs from the launcher")


def _identity(metadata, slot):
    attempt = strict_json_loads(metadata["attempt.json"]) if "attempt.json" in metadata else {}
    launcher = strict_json_loads(metadata["launcher.json"]) if "launcher.json" in metadata else {}
    armed = strict_json_loads(metadata["armed.json"]) if "armed.json" in metadata else {}
    if not attempt and not launcher:
        raise ValueError("missing launcher and attempt")
    session = (attempt or launcher).get("session_id")
    if (
        not isinstance(session, str)
        or not session
        or Path(session).name != session
        or session in (".", "..")
    ):
        raise ValueError("invalid execution session")
    for obj, key in ((attempt, "slot"), (launcher, "order"), (armed, "slot")):
        if obj and (
            type(obj.get(key)) is not int or obj[key] != slot or obj.get("session_id") != session
        ):
            raise ValueError("execution slot or session identity mismatch")
    token = attempt.get("execution_custody")
    pin = attempt.get("execution_receipt_sha256")
    if armed and armed.get("execution_custody") != token:
        raise ValueError("armed and attempt custody reservations differ")
    if launcher:
        if launcher.get("execution_receipt_sha256") != pin or (
            token is None and "execution_receipt_sha256" in launcher
        ):
            raise ValueError("launcher and attempt receipt pins differ")
        if attempt and any(attempt.get(k) != launcher.get(k) for k in ("alias", "ic_id")):
            raise ValueError("launcher and attempt schedule identities differ")
    if (
        launcher
        and not pin
        and any(
            obs.get(rollout_journal.STATE_EVIDENCE) == "verified"
            or obs.get(rollout_journal.MARK) == "verified"
            for obs in (launcher.get("timing_observations") or [])
        )
    ):
        raise ValueError("launcher terminal state verification lacks a receipt")
    if launcher and not pin and launcher.get("transitions_observed_through_ns") is not None:
        raise ValueError("launcher transition observation horizon lacks a receipt")
    if "execution_timing_version" in attempt:
        version = attempt["execution_timing_version"]
        if type(version) is not int or version != 1 or token is None:
            raise ValueError("unknown launcher timing version or absent reservation")
    if token is not None:
        _check_token(token)
        _current_outcome(attempt, launcher)
        _current_scope(attempt, armed, launcher)
    if pin is not None and (token is None or not re.fullmatch(r"[0-9a-f]{64}", str(pin))):
        raise ValueError("invalid execution receipt digest")
    return attempt, launcher, session, pin


def _receipt(content, metadata, slot, attempt, session, pin):
    if sha256_hex(content) != pin or "armed.json" not in metadata:
        raise ValueError("missing armed packet or execution receipt digest mismatch")
    return _validated_receipt(
        content, metadata["armed.json"], attempt["execution_custody"], session, slot
    )


def _check_role(raw, item):
    if len(raw) != item["bytes"] or sha256_hex(raw) != item["sha256"]:
        raise ValueError(f"execution artifact digest or size mismatch: {item['path']}")


def _slot_metadata(evidence, slot):
    metadata = {}
    for name, relative in _sources(slot).items():
        path = _fenced(evidence, relative)
        if path.exists():
            metadata[name] = path.read_bytes()
    return metadata


def require_gradeable_slot(evidence, slot, checkpoint):
    """Bind the scheduled slot to the launcher's record and its returned attempt."""
    order = slot["order"]
    try:
        metadata = _slot_metadata(evidence, order)
        if "launcher.json" not in metadata or "attempt.json" not in metadata:
            raise ValueError("launcher record or returned attempt missing")
        attempt, launcher, _, _ = _identity(metadata, order)
        if attempt.get("status") != "RETURNED" or not launcher:
            raise ValueError("slot lacks a launcher record and returned attempt")
        if (
            type(attempt.get("exit_code")) is not int
            or type(launcher.get("exit_code")) is not int
            or launcher["exit_code"] != attempt["exit_code"]
        ):
            raise ValueError("launcher and attempt outcomes differ")
        if (
            any(launcher.get(key) != slot[key] for key in ("alias", "ic_id", "bundle"))
            or launcher.get("checkpoint_sha256") != checkpoint
        ):
            raise ValueError("launcher identity differs from the scheduled assignment")
    except (OSError, ValueError, AttributeError, KeyError, TypeError) as error:
        raise ValueError(f"slot {order:03d}: {error}") from error


def _copy_group(evidence, slot, sessions, dest):
    metadata = _slot_metadata(evidence, slot)
    attempt, _, session, pin = _identity(metadata, slot)
    dest.mkdir(parents=True, exist_ok=False)
    if pin:
        source = _fenced(evidence, f"logs/slot_{slot:03d}.execution.json")
        content = source.read_bytes()
        receipt = _receipt(content, metadata, slot, attempt, session, pin)
        metadata["receipt.json"] = content
        for item in receipt["artifacts"].values():
            if item["status"] == "observed":
                relative = item["path"]
                raw = _fenced(sessions, f"{session}/{relative}").read_bytes()
                _check_role(raw, item)
                target = dest / relative
                target.parent.mkdir(exist_ok=True)
                target.write_bytes(raw)
    for name, raw in metadata.items():
        (dest / name).write_bytes(raw)
    index = {
        "schema": SCHEMA,
        "slot": slot,
        "metadata": {name: sha256_hex(raw) for name, raw in metadata.items()},
    }
    raw = canonical_json_line(index)
    (dest / "index.json").write_bytes(raw)
    return sha256_hex(raw)


def export_attempt(evidence, slot, sessions, out):
    """Independent export, including interrupted attempts without a launcher rollout record."""
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    with TemporaryDirectory(dir=out.parent, prefix=".execution-") as tmp:
        dest = Path(tmp) / "attempt"
        pin = _copy_group(evidence, slot, sessions, dest)
        # Retain interrupted source bytes even when their tick coverage cannot be replayed.
        dest.rename(out)
    return pin


def _coordinate_map(value):
    return isinstance(value, dict) and all(
        isinstance(k, str) and k.endswith(".pos") and type(v) in (int, float) and math.isfinite(v)
        for k, v in value.items()
    )


def _cleanup_read(row):
    start, end = row.get("t_bus_read_start"), row.get("t_bus_read_end")
    if type(start) is not int or type(end) is not int or not 0 <= start <= end:
        raise ValueError("cleanup lacks an ordered observation read")
    pose, error = row.get("q_follower"), row.get("read_error")
    flags = row.get("flags")
    if not isinstance(flags, list) or not all(isinstance(flag, str) for flag in flags):
        raise ValueError("invalid cleanup flags")
    if "read_error" not in row or "q_follower" not in row:
        raise ValueError("cleanup omits the read result")
    if error is None:
        if not pose or not _coordinate_map(pose) or "READ_FAIL" in flags:
            raise ValueError("cleanup lacks the observed follower pose")
    elif not isinstance(error, str) or not error or pose is not None or "READ_FAIL" not in flags:
        raise ValueError("cleanup read failure lacks its recorded disposition")
    if any(k not in row for k in ("t_send_start", "t_send_end", "a_raw", "a_clamped")):
        raise ValueError("cleanup omits the write disposition")
    send_start, send_end = row["t_send_start"], row["t_send_end"]
    raw, applied = row["a_raw"], row["a_clamped"]
    if not _coordinate_map(raw) or not _coordinate_map(applied):
        raise ValueError("invalid cleanup action fields")
    if send_start is None and send_end is None:
        if raw or applied:
            raise ValueError("cleanup claims an action without a write")
    elif (
        type(send_start) is not int
        or type(send_end) is not int
        or not end <= send_start <= send_end
        or not applied
        or error is not None
    ):
        raise ValueError("invalid cleanup write timing or applied action")


def _phase(raw, phase, episode):
    rows = [strict_json_loads(line) for line in raw.splitlines()]
    # The sidecar increments its tick for every row, including anonymous timeout resends.
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError("invalid sidecar row")
        if "tick" in row and (
            type(row["tick"]) is not int
            or row["tick"] != i
            or row.get("phase") != phase
            or "episode_index" not in row
            or row["episode_index"] != episode
            or (episode is not None and type(row["episode_index"]) is not int)
        ):
            raise ValueError("execution sidecar phase, episode or tick differs")
        if phase == "shutdown" and "tick" in row:
            _cleanup_read(row)
    return len(observation_rows(rows, allow_unknown_prior=phase == "shutdown"))


def _check_launcher_timing(launcher, source, normalized, journal, required):
    from kedalion.bringup.eval_bundle import normalized_timing_observations, timing_failures

    for role, key in (("transitions", "transitions"), ("rollout", "sidecar")):
        if role not in source and launcher.get(f"{key}_sha256") is not None:
            raise ValueError(f"launcher claims {role} without retained observed bytes")
    timing_source = launcher.get("timing_source")
    if timing_source is None:
        if required and "rollout" in source:
            raise ValueError("current launcher lacks timing for retained rollout")
        if launcher.get("timing_observations") is not None:
            raise ValueError("launcher timing observations lack their source")
        return  # Historical records may omit timing entirely.
    if "rollout" not in source or timing_source != (
        rollout_journal.SOURCE if journal else "OBSERVED"
    ):
        raise ValueError("launcher timing source differs from retained rollout")
    observed = normalized_timing_observations(normalized, journal)
    if canonical_json_line(launcher.get("timing_observations")) != canonical_json_line(observed):
        raise ValueError("launcher timing observations differ from retained rollout")
    failures = timing_failures(launcher)
    if failures:
        raise ValueError(f"launcher timing: {failures[0]}")


def _summarize_rollout(evidence, normalized, journal):
    replay = evidence["chunk_replay"] or {}
    writer_failed = replay.get("terminal_writer_failed")
    if writer_failed:
        normalized = normalized[: replay["interrupted_tick"]]
        markers = {
            rollout_journal.MARK,
            rollout_journal.TERMINAL_MARK,
            rollout_journal.STATE_EVIDENCE,
        }
        journal = (
            rollout_journal.journal_counts(normalized)
            if any(markers.intersection(row) for row in normalized)
            else None
        )
    states = [
        tick[rollout_journal.STATE_EVIDENCE]
        for tick in normalized
        if rollout_journal.STATE_EVIDENCE in tick
    ]
    unknown_samples = sum(
        any(flag.startswith("TORQUE_OFF_") for flag in (tick.get("flags") or []))
        and rollout_journal.STATE_EVIDENCE not in tick
        for tick in normalized
    )
    if unknown_samples:
        evidence["unobserved_state_samples"] = unknown_samples
    if states:
        evidence["terminal_state_evidence"] = {
            label: states.count(label) for label in sorted(set(states))
        }
    if journal and journal["unverified"]:
        evidence["unverified_hold_resends"] = journal["unverified"]
    release = rollout_journal.failed_read_release(normalized, journal)
    if release is not None:
        if writer_failed:
            release["final_read_outcome"] = "unobserved"
        evidence["failed_read_release"] = release


def _replay(folder, receipt, launcher, timing_required):
    expected = set()
    roles = receipt["artifacts"]
    episode = receipt["episode_index"]
    cleanup, source = {}, {}
    for role, item in roles.items():
        if role in ("park", "shutdown"):
            cleanup[role] = item["status"]
        if item["status"] != "observed":
            continue
        relative = item["path"]
        expected.add(relative)
        raw = _fenced(folder, relative).read_bytes()
        _check_role(raw, item)
        if role == "transitions":
            source[role] = raw
            if not raw or verify_transition_bytes(raw):
                raise ValueError("execution transition chain is invalid")
        elif role in ("park", "shutdown"):
            cleanup[role] = {"observed_rows": _phase(raw, "shutdown", None)}
        else:
            source[role] = raw
        if launcher and role in ("transitions", "rollout"):
            key = "sidecar" if role == "rollout" else role
            if (
                launcher.get(key) != Path(relative).name
                or launcher.get(f"{key}_sha256") != item["sha256"]
            ):
                raise ValueError("launcher and retained artifact disagree")
    evidence = {"chunk_replay": None, "reconstructed_ticks": None}
    normalized, journal = [], None
    if "rollout" in source:
        _phase(source["rollout"], "rollout", episode)
        raw_rows = [strict_json_loads(line) for line in source["rollout"].splitlines()]
        horizon = roles["transitions"].get("observed_through_ns")
        if launcher and launcher.get("transitions_observed_through_ns") != horizon:
            raise ValueError("launcher and worker transition observation horizons disagree")
        normalized, journal = rollout_journal.normalize(
            raw_rows,
            source.get("transitions"),
            expected_episode=episode,
            observed_through_ns=horizon,
        )
    if launcher:
        _check_launcher_timing(launcher, source, normalized, journal, timing_required)
    if "chunks" in source:
        rows = source["chunks"].splitlines()
        head = strict_json_loads(rows[0]) if rows else {}
        if type(head.get("episode_index")) is not int or head["episode_index"] != episode:
            raise ValueError("chunk episode differs from the reserved attempt")
        if "rollout" in source:
            if head.get("sidecar_sha256") != roles["rollout"]["sha256"]:
                raise ValueError("chunk header omits the matched rollout digest")
            ticks, replay = report_chunk_replay(source["chunks"], source["rollout"])
            evidence.update(chunk_replay=replay, reconstructed_ticks=len(ticks))
            if "interrupted_tick" in replay:
                ordinal = replay["interrupted_tick"]
                state_evidence = None
                if ordinal < len(normalized) and not replay.get("terminal_writer_failed"):
                    state_evidence = normalized[ordinal].get(rollout_journal.STATE_EVIDENCE)
                replay["state_evidence"] = state_evidence
                if state_evidence != "verified" and replay.get("terminal_state") is not None:
                    replay["reported_terminal_state"] = replay.pop("terminal_state")
    if "rollout" in source:
        _summarize_rollout(evidence, normalized, journal)
    return expected, cleanup, evidence


def _verify_group(folder, pin, scheduled=None, input_pins=None):
    raw = _fenced(folder, "index.json").read_bytes()
    if sha256_hex(raw) != pin:
        raise ValueError("execution index digest mismatch")
    index = strict_json_loads(raw)
    slot = index["slot"]
    sources = _sources(slot)
    if index.get("schema") != SCHEMA or (scheduled is not None and slot != scheduled["order"]):
        raise ValueError("invalid archive schema or scheduled slot")
    declared = index["metadata"]
    if not isinstance(declared, dict) or not set(declared) <= {*sources, "receipt.json"}:
        raise ValueError("invalid execution metadata declaration")
    metadata = {}
    for name, digest in declared.items():
        content = _fenced(folder, name).read_bytes()
        if sha256_hex(content) != digest:
            raise ValueError("metadata digest mismatch")
        metadata[name] = content
    if input_pins is not None:
        for name, relative in sources.items():
            if declared.get(name) != input_pins.get(relative):
                raise ValueError("execution metadata differs from the sealed block input")
    attempt, launcher, session, pinned = _identity(metadata, slot)
    if scheduled is not None:
        if not launcher or any(launcher.get(key) != scheduled[key] for key in ("alias", "ic_id")):
            raise ValueError("execution launcher differs from the retained schedule")
    if bool(pinned) != ("receipt.json" in metadata):
        raise ValueError("reserved attempt and portable worker receipt disagree")
    expected = {"index.json", *metadata}
    cleanup, artifacts = {}, {}
    evidence = {"chunk_replay": None, "reconstructed_ticks": None}
    custody = "receipt_unavailable" if "execution_custody" in attempt else "legacy"
    if pinned:
        receipt = _receipt(metadata["receipt.json"], metadata, slot, attempt, session, pinned)
        attachment, cleanup, evidence = _replay(
            folder, receipt, launcher, attempt.get("execution_timing_version") == 1
        )
        artifacts = {role: item["status"] for role, item in receipt["artifacts"].items()}
        expected.update(attachment)
        custody = "bound"
    replay = evidence.get("chunk_replay") or {}
    state_evidence = replay.get("state_evidence")
    complete = (
        custody == "bound"
        and attempt.get("status") == "RETURNED"
        and launcher.get("timing_source") is not None
        and set(evidence.get("terminal_state_evidence", {})) <= {"verified"}
        and not evidence.get("unverified_hold_resends")
        and all(artifacts.get(role) == "observed" for role in ("rollout", "chunks", "transitions"))
        and any(
            isinstance(value, dict) and value["observed_rows"] > 0 for value in cleanup.values()
        )
        and not evidence.get("unobserved_state_samples")
        and replay.get("status") != "interrupted"
        and state_evidence in (None, "verified")
    )
    if _members(folder) != expected:
        raise ValueError("execution directory has missing or undeclared members")
    return {
        "slot": slot,
        "session_id": session,
        "custody": custody,
        "status": "verified" if complete else "partial",
        "attempt_status": attempt.get("status"),
        **(
            {"validation_stage": attempt["stage"], "validation_error": attempt["error"]}
            if attempt.get("status") == "EVIDENCE_INVALID"
            else {}
        ),
        "episode_index": attempt.get("execution_custody", {}).get("episode_index"),
        "artifacts": artifacts,
        "cleanup": cleanup,
        **evidence,
    }


def verify_attempt(folder, index_sha256):
    return _verify_group(folder, index_sha256)


def _retain_execution(bundle, blocks, sessions):
    entries = []
    for block, evidence in blocks.items():
        for scheduled in strict_json_loads((evidence / "schedule.json").read_bytes()):
            slot = scheduled["order"]
            folder = bundle / "execution" / block / f"slot_{slot:03d}"
            try:
                pin = _copy_group(evidence, slot, sessions, folder)
            except (OSError, KeyError, TypeError, ValueError) as error:
                raise ValueError(f"{block}/slot_{slot:03d}: {error}") from error
            entries.append({"block": block, "slot": slot, "sha256": pin})
    raw = canonical_json_line({"schema": SCHEMA, "timing_projection_version": 1, "slots": entries})
    (bundle / INDEX).write_bytes(raw)
    return {"step": "retained", "block": "execution", "retained": INDEX, "sha256": sha256_hex(raw)}


@contextmanager
def staged_bundle_with_execution(destination, blocks, sessions):
    """Publish the sealed directory only after the portable reader accepts its exact bytes."""
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix=".execution-") as tmp:
        bundle = Path(tmp) / destination.name
        bundle.mkdir()
        step = _retain_execution(bundle, blocks, sessions)
        yield bundle, step
        execution_status = verify_execution_bundle(bundle)["status"]
        # Rename over our own empty reservation, never over a concurrent caller's directory.
        destination.mkdir()
        reservation = destination.lstat()
        try:
            bundle.rename(destination)
        except BaseException:
            with suppress(OSError):
                if os.path.samestat(destination.lstat(), reservation):
                    destination.rmdir()
            raise
        print(f"execution status: {execution_status}")


def verify_execution_bundle(bundle):
    problems = verify_bundle(bundle)
    if problems:
        raise ValueError(f"sealed bundle integrity: {problems[0]}")
    steps_file = _fenced(bundle, "steps.jsonl")
    raw_steps = steps_file.read_bytes() if steps_file.exists() else b""
    steps = [strict_json_loads(line) for line in raw_steps.splitlines()]
    binding = [s for s in steps if s.get("retained") == INDEX]
    root = _fenced(bundle, "execution")
    if not binding and not root.exists():
        return {"status": "legacy", "slots": []}
    raw = _fenced(bundle, INDEX).read_bytes()
    if len(binding) != 1 or binding[0]["sha256"] != sha256_hex(raw):
        raise ValueError("execution index not bound to sealed steps")
    index = strict_json_loads(raw)
    if index.get("schema") != SCHEMA:
        raise ValueError("unknown execution index")
    if "timing_projection_version" in index and (
        type(index["timing_projection_version"]) is not int
        or index["timing_projection_version"] != 1
    ):
        raise ValueError("unknown execution timing projection version")
    expected = {}
    pins = {}
    for block in BLOCKS:
        schedule_path = f"grading/{block}/schedule.json"
        schedule = _fenced(bundle, schedule_path).read_bytes()
        if [s.get("sha256") for s in steps if s.get("retained") == schedule_path] != [
            sha256_hex(schedule)
        ]:
            raise ValueError("unbound execution schedule")
        slots = strict_json_loads(schedule)
        orders = [s["order"] for s in slots]
        if any(type(order) is not int for order in orders) or orders != list(range(len(orders))):
            raise ValueError("invalid execution schedule order")
        expected.update({(block, slot["order"]): slot for slot in slots})
        pins[block] = {
            s["file"]: s["sha256"]
            for s in steps
            if s.get("step") == "input" and s.get("block") == block
        }
    from kedalion.bringup.eval_bundle import timing_projection

    timing_rows = {}
    for raw_row in _fenced(bundle, "rollout_timing.jsonl").read_bytes().splitlines():
        row = strict_json_loads(raw_row)
        key = (row.pop("block"), row.pop("order"))
        if (
            not isinstance(key[0], str)
            or type(key[1]) is not int
            or key not in expected
            or key in timing_rows
        ):
            raise ValueError(f"unexpected timing row {key}")
        timing_rows[key] = row
    actual, allowed, reports = set(), {"index.json"}, []
    for entry in index["slots"]:
        block, slot = entry["block"], entry["slot"]
        key = (block, slot)
        if type(slot) is not int or key not in expected or key in actual:
            raise ValueError("duplicate or foreign execution slot")
        actual.add(key)
        prefix = f"{block}/slot_{slot:03d}"
        folder = _fenced(root, prefix)
        try:
            report = _verify_group(folder, entry["sha256"], expected[key], pins[block])
            launcher = strict_json_loads(_fenced(folder, "launcher.json").read_bytes())
            projection = timing_projection(launcher)
            row = timing_rows[key]
            if "timing_projection_version" not in index and "execution_receipt_sha256" not in row:
                projection.pop("execution_receipt_sha256")
            if canonical_json_line(row) != canonical_json_line(projection):
                raise ValueError("bundle timing differs from retained launcher")
        except (OSError, KeyError, TypeError, ValueError) as error:
            raise ValueError(f"{prefix}: {error}") from error
        reports.append({"block": block, **report})
        allowed.update(f"{prefix}/{name}" for name in _members(folder))
    if actual != expected.keys() or _members(root) != allowed:
        raise ValueError("execution bundle coverage mismatch")
    return {
        "status": "verified"
        if reports and all(r["status"] == "verified" for r in reports)
        else "partial",
        "slots": reports,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("verify-bundle").add_argument("bundle", type=Path)
    check = commands.add_parser("verify-attempt")
    check.add_argument("folder", type=Path)
    check.add_argument("index_sha256")
    export = commands.add_parser("export-attempt")
    export.add_argument("evidence", type=Path)
    export.add_argument("slot", type=int)
    export.add_argument("sessions", type=Path)
    export.add_argument("out", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "verify-bundle":
            result = verify_execution_bundle(args.bundle)
        elif args.command == "verify-attempt":
            result = verify_attempt(args.folder, args.index_sha256)
        else:
            result = {
                "index_sha256": export_attempt(args.evidence, args.slot, args.sessions, args.out)
            }
    except (OSError, ValueError, KeyError, IndexError, AttributeError, TypeError) as error:
        print(f"Invalid execution archive: {error}")
        return 1
    print(json.dumps(result, sort_keys=True))
    return 2 if result.get("status") in ("partial", "legacy") else 0


if __name__ == "__main__":
    raise SystemExit(main())
