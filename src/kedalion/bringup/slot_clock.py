"""F-07 host clock observations and read-only comparison with the original HW_SESSION."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from kedalion.bringup.grade_seal import utc_instant
from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads

SCHEMA = "kedalion.slot-worker-clock.v1"


def _sample():
    return {
        "utc": datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z"),
        "perf_counter_ns": time.perf_counter_ns(),
    }


class WorkerObservation:
    """Keep the two timestamp pairs in memory until the driver's cleanup has run."""

    def __init__(self, armed_path, armed_bytes):
        armed = strict_json_loads(armed_bytes)
        self.path = armed_path.parent / f"slot_{armed['slot']:03d}.clock.json"
        self.data = {
            "schema_id": SCHEMA,
            "clock_observation_id": armed["clock_observation_id"],
            "session_id": armed["session_id"],
            "slot": armed["slot"],
            "armed_sha256": sha256_hex(armed_bytes),
            "policy": "THREAD_TIME_CONSTRAINT_POLICY",
            "platform": sys.platform,
            "granted": None,
            "callback_outcome": "NOT_ENTERED",
            "start": None,
            "end": None,
        }

    def policy_result(self, granted):
        self.data["granted"] = granted

    def wrap(self, callback):
        def observed(stop):
            self.data["start"] = _sample()
            try:
                result = callback(stop)
            except BaseException:
                self.data["callback_outcome"] = "RAISED"
                raise
            else:
                self.data["callback_outcome"] = "RETURNED"
                return result
            finally:
                self.data["end"] = _sample()

        return observed

    def persist(self):
        # The sole attempt owns an exclusive filename. An interrupted write remains detectable
        # by the strict reader. IO failure must not override the driver's original outcome.
        try:
            with self.path.open("xb") as output:
                output.write(canonical_json_line(self.data))
                output.flush()
                os.fsync(output.fileno())
        except OSError as exc:
            print(f"Clock observation unavailable ({type(exc).__name__})")


def receipt_digest(path, observation_id):
    try:
        if path.is_symlink() or not path.is_file():
            return None
        data = path.read_bytes()
        if strict_json_loads(data).get("clock_observation_id") != observation_id:
            return None
        return sha256_hex(data)
    except (AttributeError, OSError, ValueError):
        return None


def _instant(value):
    stamp = utc_instant(value)
    if stamp is None:
        raise ValueError("invalid clock source UTC timestamp")
    return stamp


def authorization_window(issued_at, expires_at, start_utc, end_utc):
    issued, expires = _instant(issued_at), _instant(expires_at)
    start = _instant(start_utc) if start_utc is not None else None
    end = _instant(end_utc) if end_utc is not None else None
    remaining = None if start is None else (expires - start).total_seconds()
    if start is None:
        relation = "START_UNKNOWN"
    elif end is not None and end < start:
        relation = "UTC_REVERSED"
    elif expires <= start:
        relation = "AT_OR_BEFORE_START"
    elif end is None:
        relation = "END_UNKNOWN"
    elif expires <= end:
        relation = "DURING_OR_AT_END"
    else:
        relation = "AFTER_END"
    return {
        "issued_at": issued_at,
        "expires_at": expires_at,
        "issued_by_start": None if start is None else issued <= start,
        "remaining_s_at_start": remaining,
        "expiry": relation,
    }


def _bound(root, name, digest):
    from kedalion.bringup.intervention_report import _read_bound

    return strict_json_loads(_read_bound(root, name, digest))


def _clock_row(record, armed, digest, issued, expires):
    if (
        record.get("clock_observation_id") != armed["clock_observation_id"]
        or record.get("schema_id") != SCHEMA
        or record.get("policy") != "THREAD_TIME_CONSTRAINT_POLICY"
        or record.get("armed_sha256") != digest
        or record.get("session_id") != armed["session_id"]
        or type(record.get("slot")) is not int
        or record["slot"] != armed["slot"]
    ):
        raise ValueError("worker receipt conflicts with its slot or armed source")
    start, end = record["start"], record["end"]
    outcome, granted = record["callback_outcome"], record["granted"]
    if granted is not None and type(granted) is not bool:
        raise ValueError("invalid scheduler policy observation")
    if not isinstance(record.get("platform"), str) or not record["platform"]:
        raise ValueError("missing scheduler platform")
    if outcome == "NOT_ENTERED":
        if start is not None or end is not None:
            raise ValueError("unentered callback has timestamps")
        elapsed = None
    elif outcome in ("RAISED", "RETURNED") and type(granted) is bool:
        if not all(
            isinstance(x, dict)
            and type(x.get("perf_counter_ns")) is int
            and x["perf_counter_ns"] >= 0
            and utc_instant(x.get("utc")) is not None
            for x in (start, end)
        ):
            raise ValueError("invalid callback timestamps")
        elapsed = end["perf_counter_ns"] - start["perf_counter_ns"]
        if elapsed < 0:
            raise ValueError("monotonic callback clock reversed")
    else:
        raise ValueError("invalid callback or missing scheduler outcome")
    scheduler = "UNKNOWN"
    if granted is True:
        scheduler = "GRANTED"
    elif granted is False:
        scheduler = "DENIED" if record["platform"] == "darwin" else "UNAVAILABLE_ON_PLATFORM"
    return dict(record) | {
        "scheduler_result": scheduler,
        "elapsed_perf_counter_ns": elapsed,
        "authorization": authorization_window(
            issued, expires, start and start["utc"], end and end["utc"]
        ),
    }


def slot_report(evidence_dir, slot, *, attempt_sha256, armed_sha256, rollout_sha256=None):
    from kedalion.bringup.evaluation import hw_session_failure

    if type(slot) is not int or slot < 0:
        raise ValueError("invalid slot")
    root = Path(evidence_dir).resolve()
    base = f"slot_{slot:03d}"
    attempt = _bound(root, f"logs/{base}.attempt.json", attempt_sha256)
    if type(attempt.get("slot")) is not int or attempt["slot"] != slot:
        raise ValueError("attempt conflicts with requested slot")
    status = attempt["status"]
    code = attempt.get("exit_code")
    if status not in ("RESERVED", "INTERRUPTED", "RETURNED") or (
        type(code) is not int if status == "RETURNED" else code is not None
    ):
        raise ValueError("inconsistent attempt return code")
    clock_sha = attempt.get("clock_observation_sha256")
    report = {
        "schema_id": "kedalion.slot-clock-report.v1",
        "report_only": True,
        "slot": slot,
        "session_id": attempt["session_id"],
        "ic_id": attempt["ic_id"],
        "sources": {
            "attempt_sha256": attempt_sha256,
            "armed_sha256": armed_sha256,
            "clock_sha256": clock_sha,
            "rollout_sha256": rollout_sha256,
        },
        "attempt": {
            "status": status,
            "exit_code": code,
            "reserved_at_utc": attempt["reserved_at_utc"],
            "resolved_at_utc": attempt.get("resolved_at_utc"),
        },
        "observation_status": "ARMED_SOURCE_NOT_SUPPLIED",
        "clock": None,
        "launcher": None,
    }
    if armed_sha256 is None:
        if rollout_sha256 is not None:
            raise ValueError("supply the original armed receipt to compare a launcher")
        return report
    armed = _bound(root, f"logs/{base}.armed.json", armed_sha256)
    if (
        type(armed.get("slot")) is not int
        or armed["slot"] != slot
        or armed["session_id"] != attempt["session_id"]
    ):
        raise ValueError("attempt or armed receipt conflicts with requested slot")
    auth, scope = armed["authorization"], armed["scope"]
    issued, expires = auth["issued_at"], auth["expires_at"]
    if (
        scope["ic_id"] != attempt["ic_id"]
        or scope["supervising_human"] != attempt["supervising_human"]
        or hw_session_failure(
            auth,
            checkpoint_digest=scope["checkpoint_digest"],
            task=scope["task"],
            ic_id=scope["ic_id"],
            supervising_human=scope["supervising_human"],
            now=_instant(issued),
        )
    ):
        raise ValueError("armed authorization scope conflicts with reserved slot")
    launcher = None
    if rollout_sha256 is not None:
        r = _bound(root, f"rollouts/{base}.json", rollout_sha256)
        if (
            type(r.get("order")) is not int
            or r["order"] != slot
            or r["session_id"] != attempt["session_id"]
            or r["alias"] != attempt["alias"]
            or r["ic_id"] != attempt["ic_id"]
            or r["checkpoint_sha256"] != scope["checkpoint_digest"]
            or type(r["exit_code"]) is not int
            or r["exit_code"] != code
        ):
            raise ValueError("launcher conflicts with reserved slot or returned exit code")
        launcher = {k: r.get(k) for k in ("started_at_utc", "ended_at_utc", "exit_code")}
        launcher["authorization"] = authorization_window(
            issued, expires, launcher["started_at_utc"], launcher["ended_at_utc"]
        )
    clock = None
    requested = attempt.get("clock_observation_requested")
    if requested is True and (
        not isinstance(attempt.get("clock_observation_id"), str)
        or not re.fullmatch("[a-f0-9]{32}", attempt["clock_observation_id"])
        or armed.get("clock_observation_id") != attempt["clock_observation_id"]
    ):
        raise ValueError("clock observation is from another attempt")
    if requested is None and clock_sha is None:
        observation_status = "UNSPECIFIED_LEGACY"
    elif requested is True and clock_sha is None:
        observation_status = "REQUESTED_WITHOUT_BOUND_RECEIPT"
    elif requested is True and isinstance(clock_sha, str):
        clock = _clock_row(
            _bound(root, f"logs/{base}.clock.json", clock_sha), armed, armed_sha256, issued, expires
        )
        observation_status = "OBSERVED_RECEIPT"
    else:
        raise ValueError("inconsistent clock observation request")
    return report | {"clock": clock, "launcher": launcher, "observation_status": observation_status}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence-dir", type=Path, required=True)
    p.add_argument("--slot", type=int, required=True)
    p.add_argument("--attempt-sha256", required=True)
    p.add_argument("--armed-sha256", help="omit for a reservation-only view")
    p.add_argument("--rollout-sha256")
    args = p.parse_args(argv)
    try:
        result = slot_report(**vars(args))
    except (OSError, ValueError, TypeError, KeyError) as e:
        print(f"Clock report refused: {e}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
