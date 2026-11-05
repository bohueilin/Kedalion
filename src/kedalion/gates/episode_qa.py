"""Gate 1: episode admission over the per-tick sidecar (appendix Table 6, design 3.6).

LeRobot stores timestamp = frame_index / fps and records no camera, bus or loop
timing, so every episode carries a sidecar directory: meta.json (one EpisodeMeta) and
ticks.jsonl (one SidecarTick per completed send_action). evaluate_episode is a pure
function of those records and the frozen EpisodeQAConfig. All stamps are seconds on
one monotonic host clock.
"""

from __future__ import annotations

import itertools
import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.qa_metrics import (
    joint_matches,
    pooled_p999,
    step_magnitudes,
    unwrap_deg,
)
from kedalion.gates.verdicts import Finding, Gate1Verdict

SIDECAR_META = "meta.json"
SIDECAR_TICKS = "ticks.jsonl"

NonNegativeInt = Annotated[int, Field(ge=0)]
PositiveInt = Annotated[int, Field(gt=0)]
PositiveFloat = Annotated[float, Field(gt=0)]
NonNegativeFloat = Annotated[float, Field(ge=0)]
Fraction = Annotated[float, Field(ge=0, le=1)]
Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)


class BusRead(_Record):
    """One bus transaction in a tick (Table 6: read window, retries, status byte)."""

    t_read_start_s: float
    t_read_end_s: float
    retry_count: NonNegativeInt
    read_failed: bool
    #: Status register (address 65) per motor when polled in this tick, else None.
    status: dict[str, NonNegativeInt] | None = None


class CameraTick(_Record):
    """Newest frame of one camera at tick time plus the reader thread's arrival log."""

    t_frame_s: float
    seq: NonNegativeInt
    frame_hash: str = Field(min_length=1)
    #: Arrival stamps of the frames delivered since the previous tick, oldest first.
    arrivals_s: list[float]


class SidecarTick(_Record):
    frame_index: NonNegativeInt
    t_loop_start_s: float
    slot_overrun: bool
    buses: dict[str, BusRead] = Field(min_length=1)
    cameras: dict[str, CameraTick]
    q_follower_deg: dict[str, float] = Field(min_length=1)
    a_raw: dict[str, float]
    a_clamped: dict[str, float]
    clamped: bool
    cage_flag: bool
    watchdog_flag: bool


class PhotometricLock(_Record):
    """UVC controls written at connect, their GET_CUR read-back, grey-card step test."""

    written: dict[str, int] = Field(min_length=1)
    readback: dict[str, int]
    illuminance_step_ratio: PositiveFloat
    image_step_ratio: PositiveFloat


class EpisodeMeta(_Record):
    schema_version: Literal[1] = 1
    episode_index: NonNegativeInt
    session_id: str = Field(min_length=1)
    task: str = Field(min_length=1)
    fps: PositiveInt
    #: Camera name -> nominal camera frame rate (f_cam).
    cameras: dict[str, PositiveInt] = Field(min_length=1)
    t_start_s: float
    t_end_s: float
    temperature_start_c: dict[str, float] = Field(min_length=1)
    temperature_end_c: dict[str, float]
    #: Present_Temperature at episode start minus the reading 60 s earlier, per motor.
    temperature_rise_60s_c: dict[str, float]
    calibration_sha256: dict[str, Sha256] = Field(min_length=1)
    dataset_calibration_sha256: dict[str, Sha256] = Field(min_length=1)
    photometric_locks: dict[str, PhotometricLock]
    #: Per camera: abs(recorded frames - frames decoded from the saved video) (Table 6).
    encoder_dropped_frames: dict[str, NonNegativeInt]


class SidecarError(ValueError):
    """The sidecar bytes do not parse as one EpisodeMeta plus SidecarTick lines."""


def sidecar_line(record: BaseModel) -> bytes:
    """One canonical JSON record terminated by LF (the sidecar's only line format)."""
    return canonical_json_bytes(record.model_dump(mode="json")) + b"\n"


def write_sidecar(episode_dir: Path, ticks: Sequence[SidecarTick], meta: EpisodeMeta) -> None:
    episode_dir.mkdir(parents=True, exist_ok=True)
    (episode_dir / SIDECAR_META).write_bytes(sidecar_line(meta))
    (episode_dir / SIDECAR_TICKS).write_bytes(b"".join(sidecar_line(tick) for tick in ticks))


def load_sidecar(episode_dir: Path) -> tuple[list[SidecarTick], EpisodeMeta]:
    meta = _parse(EpisodeMeta, _read(episode_dir / SIDECAR_META), SIDECAR_META)
    lines = _read(episode_dir / SIDECAR_TICKS).splitlines()
    ticks = [
        _parse(SidecarTick, line, f"{SIDECAR_TICKS}:{number}")
        for number, line in enumerate(lines, start=1)
    ]
    return ticks, meta


def _read(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise SidecarError(f"cannot read {path.name}: {error.strerror}") from error


def _parse[M: BaseModel](model: type[M], payload: bytes, where: str) -> M:
    try:
        return model.model_validate_json(payload)
    except ValidationError as error:
        first = error.errors()[0]
        location = ".".join(str(part) for part in first["loc"])
        raise SidecarError(f"{where}: {location}: {first['msg']}") from error


class EpisodeQAConfig(BaseModel):
    """Frozen Gate 1 thresholds; the shipped YAML cites each Table 6 row."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)

    qa_gate_version: str = Field(min_length=1)
    camera_age_p99_factor: PositiveFloat
    camera_age_max_factor: PositiveFloat
    arrival_gap_max_factor: PositiveFloat
    duplicate_fraction_floor: Fraction
    duplicate_beat_factor: PositiveFloat
    duplicate_run_reject_at: dict[PositiveInt, PositiveInt]
    loop_period_p99_factor: PositiveFloat
    slot_overrun_rate_max: Fraction
    achieved_frames_min_factor: PositiveFloat
    velocity_spike_factor: PositiveFloat
    follower_v_noload_deg_s: PositiveFloat
    follower_commissioned_peak_deg_s: PositiveFloat | None
    spike_joint_suffixes: list[str] = Field(min_length=1)
    unwrap_joint_suffixes: list[str]
    leader_spike_p999_deg_per_tick: dict[str, NonNegativeFloat]
    idle_speed_deg_per_frame: PositiveFloat
    leading_idle_trim_s: PositiveFloat
    end_hold_min_s: PositiveFloat
    duration_band: list[PositiveFloat] = Field(min_length=2, max_length=2)
    task_median_duration_s: dict[str, PositiveFloat]
    temp_end_max_c: float
    temp_start_max_c: float
    temp_start_rise_60s_max_c: float
    photometric_ratio_tolerance: Fraction
    clamp_rate_max: Fraction

    @model_validator(mode="after")
    def _band_is_ordered(self) -> EpisodeQAConfig:
        low, high = self.duration_band
        if not low < high:
            raise ValueError("duration_band must be [low, high] with low < high")
        return self

    @classmethod
    def from_yaml(cls, path: Path) -> EpisodeQAConfig:
        return cls.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


CRITICAL, ERROR, WARNING, INFO = "CRITICAL", "ERROR", "WARNING", "INFO"
#: Non-compensatory precedence, first match wins; INVALID_EVIDENCE prevails
#: (Table 6 gate governance).
_PRECEDENCE = (
    (CRITICAL, Gate1Verdict.INVALID_EVIDENCE),
    (ERROR, Gate1Verdict.HOLD),
    (WARNING, Gate1Verdict.CONDITIONAL),
)


@dataclass(frozen=True)
class Gate1Result:
    verdict: Gate1Verdict
    findings: tuple[Finding, ...]
    metrics: dict[str, float] = field(default_factory=dict)
    qa_gate_version: str = ""
    trim_start_index: int = 0
    episode_index: int | None = None
    session_id: str | None = None

    @property
    def admitted(self) -> bool:
        """PASS and CONDITIONAL are kept; HOLD and INVALID_EVIDENCE are quarantined."""
        return self.verdict in (Gate1Verdict.PASS, Gate1Verdict.CONDITIONAL)


def verdict_from_findings(findings: Sequence[Finding]) -> Gate1Verdict:
    severities = {str(finding.severity) for finding in findings}
    for severity, verdict in _PRECEDENCE:
        if severity in severities:
            return verdict
    return Gate1Verdict.PASS


def fill_pilot_thresholds(
    cfg: EpisodeQAConfig, pilot: Sequence[tuple[Sequence[SidecarTick], EpisodeMeta]]
) -> EpisodeQAConfig:
    """Return cfg with the pilot-derived TBD-measure fields computed from pilot
    episodes: per-joint leader step p99.9 (wrist_roll unwrapped) and per-task median
    duration (Table 6)."""
    joints = sorted(pilot[0][0][0].a_raw)
    leader = {
        joint: pooled_p999(
            step_magnitudes(_channel([tick.a_raw[joint] for tick in ticks], joint, cfg))
            for ticks, _ in pilot
        )
        for joint in joints
    }
    durations: dict[str, list[float]] = {}
    for _, meta in pilot:
        durations.setdefault(meta.task, []).append(meta.t_end_s - meta.t_start_s)
    medians = {task: statistics.median(values) for task, values in durations.items()}
    return EpisodeQAConfig.model_validate(
        cfg.model_dump()
        | {"leader_spike_p999_deg_per_tick": leader, "task_median_duration_s": medians}
    )


def _channel(series: list[float], joint: str, cfg: EpisodeQAConfig) -> list[float]:
    if joint_matches(joint, cfg.unwrap_joint_suffixes):
        return unwrap_deg(series)
    return series


@dataclass
class _Report:
    findings: list[Finding] = field(default_factory=list)
    metrics: dict[str, float] = field(default_factory=dict)
    trim_start_index: int = 0

    def add(self, finding_id: str, severity: str, message: str) -> None:
        self.findings.append(Finding(id=finding_id, severity=severity, message=message))


def evaluate_episode(
    ticks: Sequence[SidecarTick], meta: EpisodeMeta, cfg: EpisodeQAConfig
) -> Gate1Result:
    report = _Report()
    _structure(ticks, meta, report)
    if not report.findings:
        for check in _CHECKS:
            check(ticks, meta, cfg, report)
    return Gate1Result(
        verdict=verdict_from_findings(report.findings),
        findings=tuple(report.findings),
        metrics=dict(report.metrics),
        qa_gate_version=cfg.qa_gate_version,
        trim_start_index=report.trim_start_index,
        episode_index=meta.episode_index,
        session_id=meta.session_id,
    )


def _structure(ticks: Sequence[SidecarTick], meta: EpisodeMeta, report: _Report) -> None:
    """Evidence-shape checks; a failure voids every metric (INVALID_EVIDENCE)."""
    if len(ticks) < 2:
        report.add("sidecar.too_short", CRITICAL, f"{len(ticks)} tick(s); intervals need 2")
        return
    if [tick.frame_index for tick in ticks] != list(range(len(ticks))):
        report.add("sidecar.frame_index", CRITICAL, "frame_index is not 0..n-1 without gaps")
    t = [tick.t_loop_start_s for tick in ticks]
    if any(later <= earlier for earlier, later in itertools.pairwise(t)):
        report.add("sidecar.time_order", CRITICAL, "t_loop_start_s is not strictly increasing")
    if not meta.t_start_s <= t[0] < t[-1] <= meta.t_end_s:
        report.add(
            "sidecar.episode_window",
            CRITICAL,
            "ticks fall outside [t_start_s, t_end_s]",
        )
    joints, buses = set(ticks[0].q_follower_deg), set(ticks[0].buses)
    for tick in ticks:
        keys = (set(tick.q_follower_deg), set(tick.a_raw), set(tick.a_clamped))
        if (
            keys != (joints, joints, joints)
            or set(tick.buses) != buses
            or set(tick.cameras) != set(meta.cameras)
        ):
            report.add("sidecar.keys", CRITICAL, f"frame {tick.frame_index}: keys differ")
            return
    for name in sorted(meta.cameras):
        bad = _first_inconsistent_camera_tick(ticks, name)
        if bad is not None:
            report.add(
                "camera.log_mismatch",
                CRITICAL,
                f"{name} frame {bad}: seq, arrival log, frame stamp and hash disagree",
            )


def _first_inconsistent_camera_tick(ticks: Sequence[SidecarTick], name: str) -> int | None:
    previous = None
    for tick in ticks:
        cam = tick.cameras[name]
        log = cam.arrivals_s if previous is None else [previous.t_frame_s, *cam.arrivals_s]
        ordered = all(later > earlier for earlier, later in itertools.pairwise(log))
        if cam.arrivals_s:
            newest_ok = cam.t_frame_s == cam.arrivals_s[-1]
        else:
            newest_ok = previous is None or (
                cam.t_frame_s == previous.t_frame_s and cam.frame_hash == previous.frame_hash
            )
        delivered_ok = previous is None or cam.seq - previous.seq == len(cam.arrivals_s)
        if not (ordered and newest_ok and delivered_ok and cam.t_frame_s <= tick.t_loop_start_s):
            return tick.frame_index
        previous = cam
    return None


Check = Callable[[Sequence[SidecarTick], EpisodeMeta, EpisodeQAConfig, _Report], None]


_CHECKS: tuple[Check, ...] = ()
