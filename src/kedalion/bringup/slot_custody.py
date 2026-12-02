"""Report-only custody for rollout and cleanup files created by one reserved launch attempt."""

from __future__ import annotations

import os
import re
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory

from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads
from kedalion.safety.translog import verify_transition_bytes

SCHEMA = "kedalion.slot-execution.v1"


def role_paths(index):
    if type(index) is not int or index < 0:
        raise ValueError("invalid rollout episode index")
    suffix = f"{index:06d}.jsonl"
    return {
        "rollout": f"sidecar/rollout_{suffix}",
        "chunks": f"sidecar/chunks_{suffix}",
        "park": f"sidecar/park_{suffix}",
        "shutdown": f"sidecar/shutdown_{suffix}",
        "transitions": f"transitions/rollout_{suffix}",
    }


def _fenced(root, relative):
    if root.is_symlink():
        raise ValueError("redirected archive directory")
    base, relative = root.resolve(), Path(relative)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("execution member escapes archive directory")
    path = base / relative
    if not path.is_relative_to(base) or path.resolve() != path:
        raise ValueError("redirected execution artifact")
    return path


def reserve(session, rollout):
    """Remember files which already exist before the launcher arms the reserved slot."""
    index = int(rollout.stem.removeprefix("rollout_"))
    existing = []
    for role, relative in role_paths(index).items():
        path = session / relative
        if path.is_symlink() or path.exists():
            existing.append(role)
    return {"custody_id": uuid.uuid4().hex, "episode_index": index, "preexisting": existing}


def _check_token(token):
    if not isinstance(token, dict) or not re.fullmatch(
        r"[0-9a-f]{32}", str(token.get("custody_id"))
    ):
        raise ValueError("invalid custody reservation")
    roles = role_paths(token.get("episode_index"))
    existing = token.get("preexisting")
    if (
        not isinstance(existing, list)
        or not set(existing) <= roles.keys()
        or len(set(existing)) != len(existing)
    ):
        raise ValueError("invalid preexisting role declaration")
    return roles


def _artifact(path, role, side, chunk_sha, supervisor):
    if role == "chunks" and chunk_sha is None:
        return None
    elif role == "transitions" and not getattr(getattr(supervisor, "machine", None), "records", ()):
        return None
    # Capture on the sidecar clock after shutdown, before checking the full machine journal.
    horizon = side.capture_time_ns() if role == "transitions" else None
    with path.open("rb") as source:
        sidecar = role in ("rollout", "park", "shutdown")
        if sidecar and not side.closed_sidecar_matches(path, os.fstat(source.fileno())):
            return None
        data = source.read()
        if sidecar and not side.closed_sidecar_matches(path, os.fstat(source.fileno())):
            raise ValueError("sidecar changed during archival")
    digest = sha256_hex(data)
    if role == "chunks" and digest != chunk_sha:
        raise ValueError("published chunk bytes changed")
    observed = {"status": "observed", "bytes": len(data), "sha256": digest}
    if role == "transitions":
        records = supervisor.machine.records
        lines = data.splitlines()
        if (
            len(lines) != len(records)
            or verify_transition_bytes(data)
            or strict_json_loads(lines[-1])["current_hash"] != records[-1].current_hash
        ):
            raise ValueError("transition log differs from the executing state machine")
        if type(horizon) is int and horizon >= records[-1].t_mono_ns:
            observed["observed_through_ns"] = horizon
    return observed


def _publish(path, data):
    with TemporaryDirectory(prefix=".execution-", dir=path.parent) as tmp:
        staged = Path(tmp) / "receipt"
        with staged.open("xb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        path.hardlink_to(staged)


def publish_worker(armed_path, armed_bytes, session, index, side, chunk_sha, supervisor):
    """Capture after shutdown. Old launchers without a reservation emit no custody file."""
    if armed_bytes is None:
        return
    armed = strict_json_loads(armed_bytes)
    token = armed.get("execution_custody")
    if token is None:
        return
    roles = _check_token(token)
    slot = armed["slot"]
    if (
        type(slot) is not int
        or slot < 0
        or armed_path.name != f"slot_{slot:03d}.armed.json"
        or armed["session_id"] != session.name
        or token["episode_index"] != index
    ):
        raise ValueError("worker execution identity differs from the reserved attempt")
    artifacts = {}
    for role, relative in roles.items():
        item = {"status": "unavailable"}
        if role in token["preexisting"]:
            item = {"status": "preexisting"}
        else:
            try:
                item = (
                    _artifact(_fenced(session, relative), role, side, chunk_sha, supervisor) or item
                )
            except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
                item = {"status": "unavailable", "error": type(error).__name__}
        artifacts[role] = {"path": relative, **item}
    receipt = {
        "schema": SCHEMA,
        "slot": slot,
        "session_id": session.name,
        "episode_index": index,
        "custody_id": token["custody_id"],
        "armed_sha256": sha256_hex(armed_bytes),
        "artifacts": artifacts,
    }
    _publish(
        _fenced(armed_path.parent, f"slot_{slot:03d}.execution.json"), canonical_json_line(receipt)
    )


def _validated_receipt(raw, armed_bytes, token, session, slot):
    roles = _check_token(token)
    receipt = strict_json_loads(raw)
    armed = strict_json_loads(armed_bytes)
    if (
        armed.get("execution_custody") != token
        or armed.get("session_id") != session
        or type(armed.get("slot")) is not int
        or armed["slot"] != slot
        or receipt.get("schema") != SCHEMA
        or receipt.get("armed_sha256") != sha256_hex(armed_bytes)
        or receipt.get("custody_id") != token["custody_id"]
        or receipt.get("session_id") != session
        or type(receipt.get("slot")) is not int
        or receipt["slot"] != slot
        or type(receipt.get("episode_index")) is not int
        or receipt["episode_index"] != token["episode_index"]
        or set(receipt.get("artifacts", {})) != set(roles)
    ):
        raise ValueError("execution receipt identity mismatch")
    for role, relative in roles.items():
        item = receipt["artifacts"][role]
        status = item.get("status")
        if (
            item.get("path") != relative
            or status not in ("observed", "unavailable", "preexisting")
            or (status == "preexisting") != (role in token["preexisting"])
        ):
            raise ValueError("execution artifact role differs from the reservation")
        if "observed_through_ns" in item and (
            role != "transitions"
            or status != "observed"
            or type(item["observed_through_ns"]) is not int
            or item["observed_through_ns"] < 0
        ):
            raise ValueError("invalid transition observation horizon")
        if status == "observed":
            if (
                type(item.get("bytes")) is not int
                or item["bytes"] < 0
                or not re.fullmatch(r"[0-9a-f]{64}", str(item.get("sha256")))
            ):
                raise ValueError("invalid execution artifact size or digest")
        elif "sha256" in item or "bytes" in item:
            raise ValueError("unobserved artifact claims bytes")
    return receipt


def receipt_pin(attempt_path, token, session, slot):
    try:
        folder = attempt_path.parent
        raw = _fenced(folder, f"slot_{slot:03d}.execution.json").read_bytes()
        armed_bytes = _fenced(folder, f"slot_{slot:03d}.armed.json").read_bytes()
        _validated_receipt(raw, armed_bytes, token, session, slot)
        return sha256_hex(raw)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def read_transition_capture(attempt_path, slot, receipt_sha256):
    """Recover the transition role from the same receipt the launcher pinned after return."""
    if receipt_sha256 is None:
        return None
    raw = _fenced(attempt_path.parent, f"slot_{slot:03d}.execution.json").read_bytes()
    if sha256_hex(raw) != receipt_sha256:
        raise ValueError("execution receipt changed after the launcher pinned it")
    item = strict_json_loads(raw)["artifacts"]["transitions"]
    return item if "observed_through_ns" in item else None
