"""EVAL_ROLLOUT bundle producer: G3's post-session gate input from the blinded launcher's records.

Per slot, `eval_cli run` writes rollouts/slot_<order>.json (rollout_record): order, bundle, IC,
alias, the sealed checkpoint digest, session id, UTC start and end, the lerobot exit code, the
slot's rollout sidecar (KedalionGuarded's sidecar/rollout_<k>.jsonl) with its SHA-256, the
hottest follower Present_Temperature in it, its HOLD, PARK and READ_FAIL flags, and the rig
calibration hash (the canonical digest of the committed calibration/manifest.json, which the
per-session register read-back S7-01 ties to the servos, Table 8d guard 7). After grading,
write_eval_bundle joins those records with grades.jsonl (one reconciled grade per slot: order,
alias, success, intervened, fault, timed_out, duration_s, grader) into session.json,
eval_spec.json, rollouts.jsonl, aa_block.jsonl and a hash-chained steps.jsonl naming every
input, sealed by G2's seal_bundle with G3's evaluate_post_session.

Mapping (appendix Table 7d): success = the graded rubric outcome; hard_intervention = graded
intervened; fault_terminated = graded fault, a non-zero lerobot exit code or any HOLD, PARK or
READ_FAIL flag in the slot's sidecar (GuardedRobot's PARK ticks, SidecarRobot's failed reads);
duration_s = the graded time to completion (the episode length when not completed), which must
agree with the grader's timed_out against the spec's timeout; seed = the launch plan's
schedule_seed (a hardware rollout has no environment seed). A/A rows carry the counted success
and map the two aliases, sorted, to AA_1 and AA_2 (Table 7b).

`uv run python -m kedalion.bringup.eval_bundle --session-id ID --spec experiments/<id>.json
 --evidence-dir E --grades G --aa-evidence-dir E2 --aa-grades G2 --bundle-dir B`
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from kedalion.bringup.gate1_sidecar import TEMPERATURE
from kedalion.evidence.canonical import canonical_digest, canonical_json_bytes, sha256_hex

ROLLOUTS = "rollouts"
SEALED = "assignment.sealed.json"
STOPS = frozenset({"PARK", "READ_FAIL"})  # GuardedRobot PARK ticks, SidecarRobot failed reads


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def rig_calibration_hash(root: Path) -> str:
    """Canonical digest of the committed calibration snapshot (block1_hw snapshot, Task 7.21)."""
    return canonical_digest(json.loads((Path(root) / "calibration/manifest.json").read_bytes()))


def next_rollout_sidecar(session_dir: Path) -> Path:
    """The file KedalionGuarded opens for the next rollout (Task 7.34: rollout_<k>.jsonl)."""
    folder = Path(session_dir) / "sidecar"
    k = len(list(folder.glob("rollout_*.jsonl"))) if folder.is_dir() else 0
    return folder / f"rollout_{k:06d}.jsonl"


def rollout_record(
    root: Path,
    slot: Mapping[str, Any],
    checkpoint_sha256: str,
    session_id: str,
    started_at_utc: str,
    exit_code: int,
    sidecar: Path,
) -> dict[str, Any]:
    """The launcher's record of one slot, written after the rollout driver returns."""
    temps: list[float] = []
    holds: set[str] = set()
    present = Path(sidecar).is_file()
    if present:
        for line in Path(sidecar).read_text(encoding="utf-8").splitlines():
            tick = json.loads(line)
            reading = (tick.get("telemetry") or {}).get(TEMPERATURE)
            if isinstance(reading, Mapping):
                temps += [float(value) for value in reading.values()]
            holds.update(f for f in tick.get("flags", []) if f.startswith("HOLD_") or f in STOPS)
    return {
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
        "sidecar_sha256": sha256_hex(Path(sidecar).read_bytes()) if present else None,
        "max_motor_temp_c": max(temps) if temps else None,
        "hold_flags": sorted(holds),
        "calibration_hash": rig_calibration_hash(root),
    }


def write_rollout_record(evidence_dir: Path, record: Mapping[str, Any]) -> Path:
    path = Path(evidence_dir) / ROLLOUTS / f"slot_{record['order']:03d}.json"
    path.parent.mkdir(exist_ok=True)
    with path.open("xb") as handle:  # one record per slot, never overwritten
        handle.write(canonical_json_bytes(dict(record)) + b"\n")
    return path
