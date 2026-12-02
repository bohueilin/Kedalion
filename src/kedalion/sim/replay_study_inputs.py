"""Bind the D-V manifest to the named session archives before replay (Table 9).

The recording driver stores its mode on the post-connect supervisor transition log.
Sidecar stamps are perf_counter_ns; on the pinned Mac both that timer and the machine's
monotonic_ns use mach_absolute_time. Require a single retained connection covering the
whole episode. The owner records the actual UTC session start and free-space annotations.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from kedalion.bringup.grade_seal import utc_instant
from kedalion.evidence.canonical import sha256_hex, strict_json_loads
from kedalion.evidence.hold_resend import FOLLOWUP, TERMINAL, observation_rows
from kedalion.experiments.spec import Sha256
from kedalion.safety.translog import verify_transition_bytes
from kedalion.sim.model import MOTORS
from kedalion.sim.replay_prereg_freeze import verified_receipt
from kedalion.sim.replay_residual_spec import ReplayResidualSpec, SessionId

SOURCE_RULE = "session-archive-owner-free-space-v1"
SEGMENT_RULE = "maximal-contiguous-eligible-v1"
ALIGNMENT_RULE = "host-end-causal-grid-300hz-v1"


class _Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class _Episode(_Strict):
    episode_index: int = Field(ge=0)
    sidecar_sha256: Sha256
    free_space_ticks: list[list[int]]


class _Session(_Strict):
    metadata_sha256: Sha256
    registers_sha256: dict[str, Sha256]
    transitions_sha256: dict[str, Sha256]
    episodes: list[_Episode]


class _Manifest(_Strict):
    schema_id: Literal["kedalion.replay-study-inputs.v1"]
    sessions: dict[str, _Session]


@dataclass(frozen=True)
class BoundEpisode:
    episode_index: int
    sidecar_sha256: str
    free_space_ticks: list[list[int]]
    rows: list[dict[str, Any]]


@dataclass(frozen=True)
class BoundSession:
    session_id: str
    split: str
    started_at_utc: str
    calibration_hash: str
    metadata_sha256: str
    registers_sha256: dict[str, str]
    transitions_sha256: dict[str, str]
    register_profile: dict
    episodes: list[BoundEpisode]


@dataclass(frozen=True)
class BoundStudy:
    spec: ReplayResidualSpec
    receipt: dict
    manifest_sha256: str
    sessions: list[BoundSession]


def _child(directory: Path, name: str) -> Path:
    # All children come from config-free producer names or session IDs validated by the spec.
    path = directory / name
    if path.is_symlink():
        raise ValueError(f"archive entry is a symlink: {name}")
    return path


def _bytes(path: Path, expected_digest: str) -> bytes:
    if not path.is_file():
        raise ValueError(f"archive file missing: {path.name}")
    data = path.read_bytes()
    if sha256_hex(data) != expected_digest:
        raise ValueError(f"archive digest differs: {path.name}")
    return data


def _object(value: Any, label: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"expected an object in {label}")
    return value


def _rows(data: bytes, label: str) -> list[dict]:
    return [_object(strict_json_loads(line), label) for line in data.splitlines()]


@dataclass(frozen=True)
class ArchiveFiles:
    metadata: Path
    registers: dict[str, Path]
    transitions: dict[str, Path]
    sidecars: dict[int, Path]


def _inventory(folder: Path, pattern: str) -> dict[str, Path]:
    if not folder.is_dir():
        raise ValueError(f"missing {folder.name} directory")
    files = {}
    for entry in sorted(folder.iterdir()):
        if not re.fullmatch(pattern, entry.name):
            continue
        path = _child(folder, entry.name)
        if not path.is_file():
            raise ValueError(f"expected regular file in {folder.name}: {entry.name}")
        files[entry.name] = path
    return files


def archive_files(sessions_dir: Path, session_id: str, recording_mode: str) -> ArchiveFiles:
    """Discover final recording-driver files under one named local session."""
    name = TypeAdapter(SessionId).validate_python(session_id, strict=True)
    folder = _child(sessions_dir, name)
    metadata = _child(folder, "session_metadata.json")
    if not metadata.is_file():
        raise ValueError("session_metadata.json must be a regular file")
    if recording_mode not in {"TELEOP_RECORD", "SHADOW", "AUTONOMOUS_SUPERVISED"}:
        raise ValueError("unsupported recording mode")
    auto = recording_mode == "AUTONOMOUS_SUPERVISED"
    prefix = "rollout" if auto else "episode"
    pattern = r"rollout_[0-9]+" if auto else r"[0-9]{8}T[0-9]{6}"
    registers = _inventory(_child(folder, "registers"), pattern + r"\.json")
    transitions = _inventory(_child(folder, "transitions"), pattern + r"\.jsonl")
    sidecars = {}
    for path in _inventory(_child(folder, "sidecar"), rf"{prefix}_[0-9]+\.jsonl").values():
        index = int(path.stem.removeprefix(prefix + "_"))
        if path.stem != f"{prefix}_{index:06d}":
            raise ValueError(f"noncanonical episode filename: {path.name}")
        sidecars[index] = path
    if not registers or {r + "l" for r in registers} != transitions.keys():
        raise ValueError("recording register and transition files must pair by connection")
    if auto and {path.name for path in sidecars.values()} != transitions.keys():
        raise ValueError("each saved rollout needs matching register and transition records")
    return ArchiveFiles(metadata, registers, transitions, sidecars)


def _profile(data: bytes, expected: str) -> dict:
    report = _object(strict_json_loads(data), "registers")
    buses = report.get("buses")
    if (
        report.get("mode") != expected
        or not isinstance(buses, dict)
        or set(buses)
        != {
            "follower_left",
            "follower_right",
        }
    ):
        raise ValueError("wrong register profile or incomplete follower bus pair")
    selected = {}
    for bus, payload in buses.items():
        payload = _object(payload, bus)
        if payload.get("mismatches") != []:
            raise ValueError(f"{bus} register mismatch at connect")
        readback = _object(payload.get("readback"), "register readback")
        selected[bus] = {}
        for key in ("Acceleration", "Goal_Velocity", "Torque_Limit"):
            values = readback.get(key)
            if (
                not isinstance(values, dict)
                or values.keys() != set(MOTORS)
                or any(type(v) is not int for v in values.values())
            ):
                raise ValueError(f"{bus} {key} lacks complete integer register read-back")
            selected[bus][key] = values
    return selected


@dataclass(frozen=True)
class _Connection:
    first: int
    last: int
    changes: list[int]
    states: list[str]


def _connection(data: bytes, mode: str, started_at: str) -> _Connection:
    rows = _rows(data, "transitions")
    if not rows or verify_transition_bytes(data):
        raise ValueError("invalid transition log hash chain or state sequence")
    first = rows[0]
    wall = first.get("t_wall")
    arm = utc_instant(
        wall.removesuffix("+00:00") + "Z"
        if isinstance(wall, str) and wall.endswith("+00:00")
        else wall
    )
    if (
        first.get("event") != "ARM"
        or first.get("from") != "IDLE"
        or first.get("accepted") is not True
        or arm is None
    ):
        raise ValueError("transition log must begin with the accepted session ARM and UTC time")
    if utc_instant(started_at) > arm:
        raise ValueError("owner session start is later than the first ARM")
    changes, states, last = [], [], -1
    modes = {"TELEOP_RECORD", "SHADOW", "AUTONOMOUS_SUPERVISED"}
    for row in rows:
        stamp = row.get("t_mono_ns")
        if (
            type(stamp) is not int
            or stamp < last
            or stamp < 0
            or type(row.get("accepted")) is not bool
        ):
            raise ValueError("invalid transition timestamp or acceptance flag")
        last = stamp
        if row["accepted"] and row["to"] != row["from"]:
            changes.append(stamp)
            states.append(row["to"])
    if mode not in states or modes.intersection(states) != {mode}:
        raise ValueError("transition log does not establish the declared recording mode")
    return _Connection(first["t_mono_ns"], last, changes, states)


def _episode(
    path: Path,
    ep: _Episode,
    prefix: str,
    connections: dict[str, _Connection],
    used: set[str],
    last_episode_end: dict[str, int],
) -> BoundEpisode:
    stem = f"{prefix}_{ep.episode_index:06d}"
    rows = observation_rows(_rows(_bytes(path, ep.sidecar_sha256), "sidecar"))
    if ep.sidecar_sha256 in used:
        raise ValueError("reused sidecar bytes across replay episodes or sessions")
    used.add(ep.sidecar_sha256)
    if not rows:
        raise ValueError("empty sidecar")
    phase = "rollout" if prefix == "rollout" else "record"
    intervals = []
    observed = set()
    for row in rows:
        if (
            type(row.get("episode_index")) is not int
            or row["episode_index"] != ep.episode_index
            or row.get("phase") != phase
        ):
            raise ValueError("sidecar episode_index or phase disagrees with its archive filename")
        t = row.get("tick")
        if type(t) is not int or t < 0 or t in observed:
            raise ValueError("invalid or repeated tick index in sidecar")
        observed.add(t)
        a = row.get("t_bus_read_start")
        b = row.get("t_send_end")
        if b is None:
            b = row.get("t_bus_read_end")
        if type(a) is not int or type(b) is not int or a < 0 or b < a:
            raise ValueError("sidecar interval cannot be bound to a transition log")
        if FOLLOWUP in row:
            b = row[FOLLOWUP]["t_send_end"]
        elif TERMINAL in row:
            b = row[TERMINAL]["t_terminal_ns"]
        intervals.append((a, b))
    last = -1
    for bounds in ep.free_space_ticks:
        if len(bounds) != 2 or not (last < bounds[0] <= bounds[1]) or not set(bounds) <= observed:
            raise ValueError(
                "free_space_ticks must give ordered disjoint observed inclusive endpoints"
            )
        last = bounds[1]
    low, high = min(a for a, _ in intervals), max(b for _, b in intervals)
    eligible = [
        name
        for name, log in connections.items()
        if (prefix != "rollout" or name == stem) and log.first <= low <= high <= log.last
    ]
    if len(eligible) != 1:
        raise ValueError("episode does not fit exactly one retained transition log")
    name = eligible[0]
    if low < last_episode_end.get(name, 0):
        raise ValueError("overlapping or out-of-order episodes on the same connection")
    last_episode_end[name] = high
    log = connections[name]
    prior = None
    for (start, end), row in zip(intervals, rows, strict=True):
        a, b = bisect_right(log.changes, start), bisect_right(log.changes, end)
        if "replay_state" in row or "replay_restart" in row:
            raise ValueError("raw sidecar contains a reserved replay state field")
        if FOLLOWUP in row:
            send = bisect_right(log.changes, row[FOLLOWUP]["t_send_start"])
            if send != b or not send or log.states[send - 1] != "HOLD":
                raise ValueError("anonymous timeout resend falls outside the recorded HOLD state")
        if TERMINAL in row and (
            not b or f"TORQUE_OFF_{log.states[b - 1]}" not in row[TERMINAL]["flags"]
        ):
            raise ValueError("terminal release state differs from its transition journal")
        if prior is not None and a != prior:
            row["replay_restart"] = True
        prior = b
        row["replay_state"] = "TRANSITION" if a != b else (log.states[a - 1] if a else "IDLE")
    return BoundEpisode(ep.episode_index, ep.sidecar_sha256, ep.free_space_ticks, rows)


def _session(
    folder: Path, split: str, item: _Session, spec: ReplayResidualSpec, frozen: str, used: set[str]
) -> BoundSession:
    files = archive_files(folder.parent, folder.name, spec.recording_mode)
    meta = _object(
        strict_json_loads(_bytes(files.metadata, item.metadata_sha256)), "session metadata"
    )
    if meta.get("session_id") != folder.name:
        raise ValueError("metadata session_id does not match the declared session")
    if meta.get("commissioning") is not False:
        raise ValueError("owner session metadata must explicitly declare commissioning false")
    start = meta.get("started_at_utc")
    if utc_instant(start) is None:
        raise ValueError("actual session started_at_utc is required")
    if utc_instant(start) <= utc_instant(frozen):
        raise ValueError(f"{folder.name} must start after the freeze")
    calibration = meta.get("calibration_hash")
    if not isinstance(calibration, str) or not re.fullmatch(r"[0-9a-f]{64}", calibration):
        raise ValueError("session calibration_hash must name the calibration manifest digest")

    prefix = "rollout" if spec.recording_mode == "AUTONOMOUS_SUPERVISED" else "episode"
    indices = {e.episode_index for e in item.episodes}
    if len(indices) != len(item.episodes):
        raise ValueError("duplicate replay episode")
    if files.sidecars.keys() != indices:
        raise ValueError("manifest must enumerate all saved sidecars for this recording type")
    if files.registers.keys() != item.registers_sha256.keys():
        raise ValueError("manifest register records differ from the recording driver inventory")
    if files.transitions.keys() != item.transitions_sha256.keys():
        raise ValueError("transition files and digest list must match the register records")
    profile, logs = None, {}
    for name, path in files.registers.items():
        values = _profile(_bytes(path, item.registers_sha256[name]), spec.register_profile)
        if profile is not None and values != profile:
            raise ValueError("register values differ across connections")
        profile = values
        tr = name + "l"
        logs[name.removesuffix(".json")] = _connection(
            _bytes(files.transitions[tr], item.transitions_sha256[tr]), spec.recording_mode, start
        )
    last_episode_end = {}
    episodes = [
        _episode(files.sidecars[ep.episode_index], ep, prefix, logs, used, last_episode_end)
        for ep in sorted(item.episodes, key=lambda e: e.episode_index)
    ]
    return BoundSession(
        folder.name,
        split,
        start,
        calibration,
        item.metadata_sha256,
        item.registers_sha256,
        item.transitions_sha256,
        profile,
        episodes,
    )


def load_study(
    receipt: Path, receipt_sha256: str, manifest: Path, sessions_dir: Path
) -> BoundStudy:
    record = verified_receipt(receipt, receipt_sha256)
    spec = ReplayResidualSpec.model_validate(record["spec"])
    for field, rule in (
        ("source_rule", SOURCE_RULE),
        ("segment_rule", SEGMENT_RULE),
        ("alignment_rule", ALIGNMENT_RULE),
    ):
        if getattr(spec, field) != rule:
            raise ValueError(f"unsupported frozen {field}; this scorer implements {rule}")
    data = manifest.read_bytes()
    index = _Manifest.model_validate(strict_json_loads(data))
    if set(spec.development_sessions + spec.held_out_sessions) != index.sessions.keys():
        raise ValueError(
            "manifest must enumerate exactly the frozen development and held-out sessions"
        )
    sessions, used = [], set()
    seen_logs = set()
    for split, ids in (
        ("development", spec.development_sessions),
        ("held_out", spec.held_out_sessions),
    ):
        for name in ids:
            session = _session(
                _child(sessions_dir, name),
                split,
                index.sessions[name],
                spec,
                record["frozen_at_utc"],
                used,
            )
            if sessions and session.register_profile != sessions[0].register_profile:
                raise ValueError("register profile values differ between declared sessions")
            for digest in session.transitions_sha256.values():
                if digest in seen_logs:
                    raise ValueError("reused recording transition log in the replay archive")
                seen_logs.add(digest)
            sessions.append(session)
    return BoundStudy(spec, record, sha256_hex(data), sessions)
