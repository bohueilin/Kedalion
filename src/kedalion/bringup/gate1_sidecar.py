"""G4's Gate 1 sidecar from SidecarRobot's raw tick log, one directory per saved episode.

G4 (kedalion.gates.episode_qa) reads meta.json (EpisodeMeta) and ticks.jsonl (SidecarTick)
with stamps in seconds of one monotonic clock; SidecarRobot (Task 7.22) logs perf_counter_ns
stamps under lerobot names. This module maps one onto the other and invents no evidence:

- Joint keys drop LeRobot's ".pos" suffix ("left_shoulder_pan.pos" -> "left_shoulder_pan"),
  the joint names G4's spike and unwrap suffixes match.
- t_loop_start_s is the camera snapshot stamp (t_cam_snapshot), so every frame stamp is at or
  before it; slot_overrun is the tick's work (t_loop_start to t_send_end) above 1 / fps.
- One BusRead per follower arm spans the observation read. retry_count is the tick's
  read_retry_count for that arm: lerobot's failed sync_read attempts counted by SidecarRobot
  (num_read_retries=1, appendix Table 5); status is the Status poll of that arm (None on ticks
  without a poll). packet_error retains each motor's reply error bits on every tick; the SDK
  discards these unless SidecarRobot captures them before GroupSyncRead returns.
- A camera's arrivals_s holds the newest frame stamp when the wrapper saw a new frame, else
  nothing: frames overwritten between two ticks are not observable at lerobot 0.6.1.
- A tick without an action (a failed read) or a camera without a frame cannot be expressed in
  G4's schema; the episode then gets INVALID_EVIDENCE with the finding sidecar.convert.
- The photometric locks, encoder decode checks and the temperature reading 60 s before the
  start come from the driver (kedalion.bringup.gate1_records); a record the session did not
  capture stays empty, and Gate 1 reports it as missing evidence (INVALID_EVIDENCE), never PASS.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from kedalion.evidence.sidecar_bus import RawBusEvidence
from kedalion.gates.episode_qa import (
    BusRead,
    CameraTick,
    EpisodeMeta,
    EpisodeQAConfig,
    Gate1Result,
    PhotometricLock,
    SidecarTick,
    evaluate_episode_dir,
    write_sidecar,
)
from kedalion.gates.verdicts import Finding, Gate1Verdict, Severity

NS_PER_S = 1_000_000_000  # unit conversion
ARM_BUSES = {"left": "follower_left", "right": "follower_right"}  # G5 bus names (ports.yaml)
TEMPERATURE = "Present_Temperature"
BASELINE_S = 60  # appendix Table 6 thermal row: dT/dt <= 0 over 60 s before the start


def read_raw_ticks(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()]


def _complete(raw_ticks: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    missing = [raw.get("tick") for raw in raw_ticks if raw.get("t_send_end") is None]
    if missing:
        raise ValueError(f"tick(s) {missing} sent no action (failed read)")
    if not raw_ticks:
        raise ValueError("no ticks")
    return list(raw_ticks)


def _joints(values: Mapping[str, float]) -> dict[str, float]:
    return {key.removesuffix(".pos"): float(value) for key, value in values.items()}


def _bus_reads(raw: Mapping[str, Any]) -> dict[str, BusRead]:
    status = raw["status_byte"]
    failed = (
        raw["read_error"] is not None
        or isinstance(status, str)
        or any(isinstance(value, str) for value in (raw.get("telemetry") or {}).values())
    )
    reads = {}
    for arm, bus in ARM_BUSES.items():
        polled = None
        if isinstance(status, Mapping):
            prefix = f"{arm}/"
            polled = {
                k.removeprefix(prefix): int(v) for k, v in status.items() if k.startswith(prefix)
            }
        reads[bus] = BusRead(
            t_read_start_s=raw["t_bus_read_start"] / NS_PER_S,
            t_read_end_s=raw["t_bus_read_end"] / NS_PER_S,
            retry_count=int(raw["read_retry_count"][arm]),
            read_failed=failed,
            status=polled,
            packet_error={
                k.removeprefix(f"{arm}/"): int(v)
                for k, v in raw.get("packet_error", {}).items()
                if k.startswith(f"{arm}/")
            },
        )
    return reads


def gate1_ticks(
    raw_ticks: Sequence[Mapping[str, Any]], fps: int, cameras: Sequence[str]
) -> list[SidecarTick]:
    """One SidecarTick per raw tick of one episode, renumbered 0..n-1."""
    ticks: list[SidecarTick] = []
    last_seq: dict[str, int] = {}
    rows = _complete(raw_ticks)
    current = any("poll_cadence_ticks" in raw for raw in rows)
    cadence = None
    for index, raw in enumerate(rows):
        if current:
            evidence = RawBusEvidence.model_validate(raw)
            if evidence.poll_cadence_ticks is None:
                raise ValueError(f"tick {index}: missing polling cadence in current episode")
            if cadence is not None and evidence.poll_cadence_ticks != cadence:
                raise ValueError(f"tick {index}: polling cadence changes within episode")
            cadence = evidence.poll_cadence_ticks
            if reason := evidence.coverage_error():
                raise ValueError(f"tick {evidence.tick}: {reason}")
        frames = {}
        for name in cameras:
            stamp_ns, seq = raw[f"t_cam_{name}"], raw[f"cam_{name}_seq"]
            if stamp_ns is None or raw[f"cam_{name}_hash"] is None:
                raise ValueError(f"tick {index}: camera {name} has no frame")
            stamp = stamp_ns / NS_PER_S
            arrived = name not in last_seq or seq != last_seq[name]
            frames[name] = CameraTick(
                t_frame_s=stamp,
                seq=seq,
                frame_hash=raw[f"cam_{name}_hash"],
                arrivals_s=[stamp] if arrived else [],
            )
            last_seq[name] = seq
        flags = raw["flags"]
        ticks.append(
            SidecarTick(
                frame_index=index,
                t_loop_start_s=raw["t_cam_snapshot"] / NS_PER_S,
                slot_overrun=raw["t_send_end"] - raw["t_loop_start"] > NS_PER_S / fps,
                buses=_bus_reads(raw),
                cameras=frames,
                q_follower_deg=_joints(raw["q_follower"]),
                a_raw=_joints(raw["a_raw"]),
                a_clamped=_joints(raw["a_clamped"]),
                clamped=bool(raw["clamped"]),
                cage_flag=any(f in ("CAGE_SLOW", "HOLD_CAGE_HIT") for f in flags),
                watchdog_flag=any(f.startswith("HOLD_LIVENESS") for f in flags),
            )
        )
    return ticks


def episode_meta(
    raw_ticks: Sequence[Mapping[str, Any]],
    *,
    episode_index: int,
    session_id: str,
    task: str,
    fps: int,
    camera_fps: Mapping[str, int],
    calibration_sha256: Mapping[str, str],
    dataset_calibration_sha256: Mapping[str, str],
    telemetry_log: Sequence[tuple[int, Mapping[str, Any]]],
    photometric_locks: Mapping[str, PhotometricLock] | None = None,
    encoder_dropped_frames: Mapping[str, int] | None = None,
) -> EpisodeMeta:
    """EpisodeMeta from the episode's ticks and the session's telemetry log (1 Hz readings)."""
    ticks = _complete(raw_ticks)
    t_start, t_end = ticks[0]["t_loop_start"], ticks[-1]["t_send_end"]
    readings = [
        (t, {k: float(v) for k, v in values[TEMPERATURE].items()})
        for t, values in telemetry_log
        if isinstance(values.get(TEMPERATURE), Mapping)
    ]
    during = [(t, temps) for t, temps in readings if t_start <= t <= t_end]
    start_c = during[0][1] if during else {}
    end_c = during[-1][1] if during else {}
    before = [temps for t, temps in readings if t <= t_start - BASELINE_S * NS_PER_S]
    rise = {m: start_c[m] - before[-1][m] for m in start_c if m in before[-1]} if before else {}
    return EpisodeMeta(
        episode_index=episode_index,
        session_id=session_id,
        task=task,
        fps=fps,
        cameras=dict(camera_fps),
        t_start_s=t_start / NS_PER_S,
        t_end_s=t_end / NS_PER_S,
        temperature_start_c=start_c,
        temperature_end_c=end_c,
        temperature_rise_60s_c=rise,
        calibration_sha256=dict(calibration_sha256),
        dataset_calibration_sha256=dict(dataset_calibration_sha256),
        photometric_locks=dict(photometric_locks or {}),
        encoder_dropped_frames=dict(encoder_dropped_frames or {}),
    )


def gate1_episode(
    raw_ticks: Sequence[Mapping[str, Any]],
    episode_dir: Path,
    cfg: EpisodeQAConfig,
    **meta_fields: Any,
) -> Gate1Result:
    """Write G4's sidecar for one saved episode and run Gate 1 over the stored bytes."""
    try:
        ticks = gate1_ticks(raw_ticks, meta_fields["fps"], sorted(meta_fields["camera_fps"]))
        meta = episode_meta(raw_ticks, **meta_fields)
    except ValueError as error:  # pydantic's ValidationError is a ValueError
        finding = Finding(
            id="sidecar.convert",
            severity=Severity.CRITICAL,
            message=" ".join(str(error).split())[:300],
        )
        return Gate1Result(
            verdict=Gate1Verdict.INVALID_EVIDENCE,
            findings=(finding,),
            qa_gate_version=cfg.qa_gate_version,
            episode_index=meta_fields.get("episode_index"),
            session_id=meta_fields.get("session_id"),
        )
    write_sidecar(Path(episode_dir), ticks, meta)
    return evaluate_episode_dir(Path(episode_dir), cfg)
