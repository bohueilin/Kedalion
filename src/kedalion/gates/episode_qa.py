"""Gate 1: episode admission over the per-tick sidecar (appendix Table 6, design 3.6).

LeRobot stores timestamp = frame_index / fps and records no camera, bus or loop
timing, so every episode carries a sidecar directory: meta.json (one EpisodeMeta) and
ticks.jsonl (one SidecarTick per completed send_action). evaluate_episode is a pure
function of those records and the frozen EpisodeQAConfig. The optional v2 slot stamps use integer
nanoseconds on the monotonic host clock. Other timing fields declare units in their names.
"""

from __future__ import annotations

import itertools
import re
import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.qa_metrics import (
    camera_ages,
    duplicate_stats,
    end_hold_s,
    idle_trim_start,
    intervals,
    joint_matches,
    nearest_rank,
    pooled_p999,
    step_magnitudes,
    unwrap_deg,
    velocity_spikes,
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
    #: Error byte of existing motor reply packets; absent only in older sidecars.
    packet_error: dict[str, NonNegativeInt] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class ReturnedFrame(_Record):
    """Object identity observed by the writer and integer host stamps for an exact match."""

    matches_snapshot: bool | None
    arrival_ns: NonNegativeInt | None = None
    observation_return_ns: NonNegativeInt | None = None

    @model_validator(mode="after")
    def _matched_stamps(self) -> ReturnedFrame:
        if self.matches_snapshot is True:
            if (
                self.arrival_ns is None
                or self.observation_return_ns is None
                or self.arrival_ns > self.observation_return_ns
            ):
                raise ValueError(
                    "matched frame needs a host arrival at or before observation return"
                )
        elif self.arrival_ns is not None or self.observation_return_ns is not None:
            raise ValueError("unwitnessed returned frame cannot carry matched timestamps")
        return self

    @property
    def return_age_ns(self) -> int | None:
        if self.observation_return_ns is None or self.arrival_ns is None:
            return None
        return self.observation_return_ns - self.arrival_ns


class CameraTick(_Record):
    """Newest frame of one camera at tick time plus the reader thread's arrival log."""

    t_frame_s: float
    seq: NonNegativeInt
    frame_hash: str = Field(min_length=1)
    #: Arrival stamps of the frames delivered since the previous tick, oldest first.
    arrivals_s: list[float]
    returned_frame: ReturnedFrame | None = Field(default=None, exclude_if=lambda x: x is None)

    @model_validator(mode="after")
    def _matched_snapshot(self) -> CameraTick:
        proof = self.returned_frame
        if (
            proof is not None
            and proof.matches_snapshot is True
            and (
                proof.arrival_ns / 1e9 != self.t_frame_s
                or not re.fullmatch(r"[0-9a-f]{64}", self.frame_hash)
            )
        ):
            raise ValueError(
                "matched returned frame needs the same snapshot arrival and its SHA-256"
            )
        return self


class SidecarTick(_Record):
    frame_index: NonNegativeInt
    slot_index: NonNegativeInt | None = Field(default=None, exclude_if=lambda v: v is None)
    scheduled_ns: NonNegativeInt | None = Field(default=None, exclude_if=lambda v: v is None)
    tick_start_ns: NonNegativeInt | None = Field(default=None, exclude_if=lambda v: v is None)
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
    #: Saved LeRobot dataset length for this episode, independently counted outside the sidecar.
    recorded_frames: NonNegativeInt | None = Field(default=None, exclude_if=lambda v: v is None)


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


class SlotTimingLimits(_Record):
    span_tolerance_periods: PositiveFloat
    median_tolerance_ns: PositiveInt


class EpisodeQAConfig(BaseModel):
    """Frozen Gate 1 thresholds; the shipped YAML cites each Table 6 row."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)

    qa_gate_version: str = Field(min_length=1)
    slot_timing: SlotTimingLimits | None = Field(default=None, exclude_if=lambda v: v is None)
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
    # Run 3 P1-10: historical name; stores the already-margined Table 6 bound.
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
    def _validate_limits(self) -> EpisodeQAConfig:
        if self.qa_gate_version.startswith("gate1-v2.") != (self.slot_timing is not None):
            raise ValueError("slot_timing thresholds are required exclusively for Gate 1 v2")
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
    if not report.findings and cfg.slot_timing is not None:
        _slot_timing_checks(ticks, meta.fps, cfg.slot_timing, report)
    if not any(f.severity == CRITICAL for f in report.findings):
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


def _slot_timing_checks(
    ticks: Sequence[SidecarTick], fps: int, limits: SlotTimingLimits, report: _Report
) -> None:
    ns_per_second = 1_000_000_000
    origin = ticks[0].scheduled_ns
    starts = []
    for index, tick in enumerate(ticks):
        if (
            origin is None
            or tick.slot_index is None
            or tick.scheduled_ns is None
            or tick.tick_start_ns is None
        ):
            report.add(
                "sidecar.slot_timing_missing", CRITICAL, f"missing clock evidence at row {index}"
            )
            return
        if tick.slot_index != index:
            report.add(
                "sidecar.slot_identity", CRITICAL, f"row {index} carries slot {tick.slot_index}"
            )
            return
        # Compare the whole offset on the rational grid. Per-period rounding accumulates.
        if abs((tick.scheduled_ns - origin) * fps - index * ns_per_second) > fps:
            report.add(
                "sidecar.slot_schedule", CRITICAL, f"slot {index} differs from the nominal grid"
            )
            return
        if starts and tick.tick_start_ns <= starts[-1]:
            report.add(
                "sidecar.tick_start_order", CRITICAL, f"non-increasing tick start at row {index}"
            )
            return
        starts.append(tick.tick_start_ns)
    median = statistics.median(b - a for a, b in itertools.pairwise(starts))
    span = starts[-1] - starts[0]
    span_error_scaled = span * fps - (len(starts) - 1) * ns_per_second
    report.metrics |= {
        "loop_span_s": span / ns_per_second,
        "loop_span_error_s": span_error_scaled / (fps * ns_per_second),
        "loop_period_median_s": median / ns_per_second,
    }
    if abs(span_error_scaled) > limits.span_tolerance_periods * ns_per_second:
        report.add(
            "loop.span",
            ERROR,
            f"first-to-last span error {report.metrics['loop_span_error_s']:.6f} s exceeds "
            f"the ±{limits.span_tolerance_periods:g}-period tolerance",
        )
    if abs(median * fps - ns_per_second) > limits.median_tolerance_ns * fps:
        report.add(
            "loop.period_median",
            ERROR,
            f"median tick period {median / 1e6:.6f} ms differs from nominal "
            f"{1000 / fps:.6f} ms by more than {limits.median_tolerance_ns / 1e6:g} ms",
        )


def _structure(ticks: Sequence[SidecarTick], meta: EpisodeMeta, report: _Report) -> None:
    """Evidence-shape checks; a failure voids every metric (INVALID_EVIDENCE)."""
    if meta.recorded_frames is not None:
        report.metrics["recorded_frames"] = float(meta.recorded_frames)
        if len(ticks) != meta.recorded_frames:
            report.add(
                "sidecar.recorded_frames",
                CRITICAL,
                f"{len(ticks)} sidecar ticks for {meta.recorded_frames} recorded dataset frames",
            )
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
        proof = cam.returned_frame
        if proof is not None and proof.matches_snapshot is True:
            returned = proof.observation_return_ns / 1e9
            if returned > tick.t_loop_start_s or any(
                b.t_read_end_s != returned for b in tick.buses.values()
            ):
                return tick.frame_index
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


def _camera_checks(
    ticks: Sequence[SidecarTick],
    meta: EpisodeMeta,
    cfg: EpisodeQAConfig,
    report: _Report,
) -> None:
    t = [tick.t_loop_start_s for tick in ticks]
    for name, cam_fps in sorted(meta.cameras.items()):
        period = 1.0 / cam_fps
        ages = camera_ages(t, [tick.cameras[name].t_frame_s for tick in ticks])
        # Table 6 camera age: p99 and max of t_loop_start - t_cam per camera.
        p99, worst = nearest_rank(ages, 0.99), max(ages)
        gaps = intervals([stamp for tick in ticks for stamp in tick.cameras[name].arrivals_s])
        worst_gap = max(gaps, default=0.0)
        duplicates, run = duplicate_stats([tick.cameras[name].frame_hash for tick in ticks])
        fraction = duplicates / (len(ticks) - 1)
        allowed = max(
            cfg.duplicate_fraction_floor,
            cfg.duplicate_beat_factor * abs(1.0 - cam_fps / meta.fps),
        )
        proofs = [tick.cameras[name].returned_frame for tick in ticks]
        return_ages = [p.return_age_ns / 1e9 for p in proofs if p and p.return_age_ns is not None]
        matched = len(return_ages)
        unmatched = sum(p is not None and p.matches_snapshot is False for p in proofs)
        if return_ages:
            report.metrics[f"camera_return_age_p99_s.{name}"] = nearest_rank(return_ages, 0.99)
            report.metrics[f"camera_return_age_max_s.{name}"] = max(return_ages)
        report.metrics |= {
            f"camera_identity_total_ticks.{name}": float(len(ticks)),
            f"camera_identity_matched_ticks.{name}": float(matched),
            f"camera_identity_unmatched_ticks.{name}": float(unmatched),
            f"camera_identity_unknown_ticks.{name}": float(len(ticks) - matched - unmatched),
            f"camera_snapshot_age_p99_s.{name}": p99,
            f"camera_snapshot_age_max_s.{name}": worst,
            f"camera_age_p99_s.{name}": p99,
            f"camera_age_max_s.{name}": worst,
            f"camera_arrival_gap_max_s.{name}": worst_gap,
            f"camera_duplicate_fraction.{name}": fraction,
            f"camera_duplicate_run.{name}": float(run),
        }
        if p99 > cfg.camera_age_p99_factor * period:
            report.add("camera.age_p99", ERROR, f"{name}: p99 age {p99:.4f} s > limit")
        if worst > cfg.camera_age_max_factor * period:
            report.add("camera.age_max", ERROR, f"{name}: max age {worst:.4f} s > limit")
        if worst_gap > cfg.arrival_gap_max_factor * period:
            report.add("camera.arrival_gap", ERROR, f"{name}: gap {worst_gap:.4f} s > limit")
        if fraction > allowed:
            report.add("camera.duplicates", ERROR, f"{name}: {fraction:.4f} > {allowed:.4f}")
        reject_at = cfg.duplicate_run_reject_at.get(cam_fps)
        if reject_at is None:
            report.add(
                "config.not_evaluated",
                WARNING,
                f"{name}: no run rule for {cam_fps} fps",
            )
        elif run >= reject_at:
            report.add("camera.duplicate_run", ERROR, f"{name}: {run} consecutive duplicates")


def _loop_checks(
    ticks: Sequence[SidecarTick],
    meta: EpisodeMeta,
    cfg: EpisodeQAConfig,
    report: _Report,
) -> None:
    # Table 6 loop period: p99 of consecutive t_loop_start differences.
    p99 = nearest_rank(intervals([tick.t_loop_start_s for tick in ticks]), 0.99)
    overrun_rate = sum(tick.slot_overrun for tick in ticks) / len(ticks)
    achieved = len(ticks) / (meta.fps * (meta.t_end_s - meta.t_start_s))
    report.metrics |= {
        "loop_period_p99_s": p99,
        "slot_overrun_rate": overrun_rate,
        "achieved_frames_ratio": achieved,
    }
    if p99 > cfg.loop_period_p99_factor / meta.fps:
        report.add("loop.period_p99", ERROR, f"loop period p99 {p99:.4f} s > limit")
    if overrun_rate > cfg.slot_overrun_rate_max:
        report.add("loop.overruns", ERROR, f"slot overrun rate {overrun_rate:.4f} > limit")
    if achieved < cfg.achieved_frames_min_factor:
        report.add("loop.achieved_frames", ERROR, f"achieved/expected {achieved:.4f} < limit")


def _bus_checks(
    ticks: Sequence[SidecarTick],
    meta: EpisodeMeta,
    cfg: EpisodeQAConfig,
    report: _Report,
) -> None:
    reads = [(tick.frame_index, bus, read) for tick in ticks for bus, read in tick.buses.items()]
    report.metrics["bus_read_retries"] = float(sum(read.retry_count for _, _, read in reads))
    if any(read.t_read_end_s < read.t_read_start_s for _, _, read in reads):
        report.add("bus.read_window", CRITICAL, "a bus read ends before it starts")
    failed = [(index, bus) for index, bus, read in reads if read.read_failed]
    if failed:
        report.add("bus.read_failed", ERROR, f"{len(failed)} failed read(s); first {failed[0]}")
    for bus in sorted(ticks[0].buses):
        polls = [read.status for _, name, read in reads if name == bus and read.status is not None]
        nonzero = sorted({motor for status in polls for motor, value in status.items() if value})
        if not polls:
            report.add("bus.status_missing", CRITICAL, f"{bus}: Status register never polled")
        elif nonzero:
            report.add(
                "bus.status",
                ERROR,
                f"{bus}: nonzero status byte on {', '.join(nonzero)}",
            )
        packet_errors = sorted(
            {
                motor
                for _, name, read in reads
                if name == bus
                for motor, value in (read.packet_error or {}).items()
                if value
            }
        )
        if packet_errors:
            report.add(
                "bus.packet_error", ERROR, f"{bus}: reply error byte on {', '.join(packet_errors)}"
            )
    for name in sorted(meta.cameras):
        dropped = meta.encoder_dropped_frames.get(name)
        if dropped is None:
            report.add("encoder.missing", CRITICAL, f"{name}: no encoder decode check")
        elif dropped > 0:
            report.add(
                "encoder.drops",
                ERROR,
                f"{name}: decoded video differs from the recording by {dropped} frame(s)",
            )


def _motion_checks(
    ticks: Sequence[SidecarTick],
    meta: EpisodeMeta,
    cfg: EpisodeQAConfig,
    report: _Report,
) -> None:
    t = [tick.t_loop_start_s for tick in ticks]
    follower = {
        joint: _channel([tick.q_follower_deg[joint] for tick in ticks], joint, cfg)
        for joint in sorted(ticks[0].q_follower_deg)
        if joint_matches(joint, cfg.spike_joint_suffixes)
    }
    if not follower:
        report.add("motion.no_joints", CRITICAL, "spike_joint_suffixes match no follower joint")
        return
    peak = cfg.follower_commissioned_peak_deg_s
    if peak is None:
        report.add("motion.velocity_prior", INFO, "no-load prior in use; commissioned peak TBD")
    limit = cfg.velocity_spike_factor * cfg.follower_v_noload_deg_s if peak is None else peak
    spikes = [(joint, i) for joint, q in follower.items() for i in velocity_spikes(q, t, limit)]
    report.metrics |= {
        "velocity_limit_deg_s": limit,
        "velocity_spikes": float(len(spikes)),
    }
    if spikes:
        report.add("motion.velocity_spike", ERROR, f"{len(spikes)} spike(s); first {spikes[0]}")
    if not cfg.leader_spike_p999_deg_per_tick:
        report.add("config.not_evaluated", WARNING, "leader spike limits are TBD-measure")
    else:
        flagged = sorted(
            joint
            for joint, limit_step in cfg.leader_spike_p999_deg_per_tick.items()
            if joint not in ticks[0].a_raw
            or any(
                step > limit_step
                for step in step_magnitudes(
                    _channel([tick.a_raw[joint] for tick in ticks], joint, cfg)
                )
            )
        )
        if flagged:
            report.add(
                "motion.leader_spike",
                WARNING,
                f"leader spike or unknown joint: {flagged}",
            )
    report.trim_start_index = idle_trim_start(
        follower, t, cfg.idle_speed_deg_per_frame, cfg.leading_idle_trim_s
    )
    if report.trim_start_index:
        report.add("motion.idle_trim", INFO, f"keep from frame {report.trim_start_index}")
    hold = end_hold_s(follower, t, cfg.idle_speed_deg_per_frame)
    report.metrics["end_hold_s"] = hold
    if hold < cfg.end_hold_min_s:
        report.add("motion.end_hold", WARNING, f"end hold {hold:.3f} s is too short")


def _action_checks(
    ticks: Sequence[SidecarTick],
    meta: EpisodeMeta,
    cfg: EpisodeQAConfig,
    report: _Report,
) -> None:
    inconsistent = [t.frame_index for t in ticks if t.clamped != (t.a_raw != t.a_clamped)]
    if inconsistent:
        report.add("action.clamp_flag", CRITICAL, f"clamp flag disagrees at {inconsistent[:5]}")
    rate = sum(tick.clamped for tick in ticks) / len(ticks)
    report.metrics["clamp_rate"] = rate
    if rate > cfg.clamp_rate_max:
        report.add("action.clamp_rate", ERROR, f"clamped tick rate {rate:.4f} > limit")
    flagged = [t.frame_index for t in ticks if t.cage_flag or t.watchdog_flag]
    if flagged:
        report.add("supervisor.flags", WARNING, f"cage/watchdog flag on {len(flagged)} tick(s)")


def _meta_checks(
    ticks: Sequence[SidecarTick],
    meta: EpisodeMeta,
    cfg: EpisodeQAConfig,
    report: _Report,
) -> None:
    motors = set(meta.temperature_start_c)
    if set(meta.temperature_end_c) != motors or set(meta.temperature_rise_60s_c) != motors:
        report.add("thermal.keys", CRITICAL, "temperature records cover different motors")
    else:
        report.metrics["temperature_end_max_c"] = max(meta.temperature_end_c.values())
        for finding_id, values, limit in (
            ("thermal.end", meta.temperature_end_c, cfg.temp_end_max_c),
            ("thermal.start", meta.temperature_start_c, cfg.temp_start_max_c),
            (
                "thermal.rising",
                meta.temperature_rise_60s_c,
                cfg.temp_start_rise_60s_max_c,
            ),
        ):
            hot = sorted(motor for motor, value in values.items() if value > limit)
            if hot:
                report.add(finding_id, ERROR, f"above {limit}: {', '.join(hot)}")
    current, frozen = meta.calibration_sha256, meta.dataset_calibration_sha256
    if current != frozen:
        differing = sorted(
            k for k in current.keys() | frozen.keys() if current.get(k) != frozen.get(k)
        )
        report.add("calibration.hash", CRITICAL, f"differs from the dataset epoch: {differing}")
    for name in sorted(meta.cameras):
        lock = meta.photometric_locks.get(name)
        if lock is None:
            report.add("photometric.missing", CRITICAL, f"{name}: no photometric lock record")
            continue
        if lock.readback != lock.written:
            report.add("photometric.readback", ERROR, f"{name}: GET_CUR read-back differs")
        ratio_error = abs(lock.image_step_ratio / lock.illuminance_step_ratio - 1.0)
        report.metrics[f"photometric_ratio_error.{name}"] = ratio_error
        if ratio_error > cfg.photometric_ratio_tolerance:
            report.add(
                "photometric.ratio",
                ERROR,
                f"{name}: step ratio error {ratio_error:.3f}",
            )
    duration = meta.t_end_s - meta.t_start_s
    report.metrics["duration_s"] = duration
    median = cfg.task_median_duration_s.get(meta.task)
    if median is None:
        report.add("config.not_evaluated", WARNING, f"median duration of {meta.task} is TBD")
    elif not cfg.duration_band[0] * median <= duration <= cfg.duration_band[1] * median:
        report.add("episode.duration", WARNING, f"duration {duration:.2f} s outside the band")


_CHECKS: tuple[Check, ...] = (
    _camera_checks,
    _loop_checks,
    _bus_checks,
    _motion_checks,
    _action_checks,
    _meta_checks,
)


def evaluate_episode_dir(episode_dir: Path, cfg: EpisodeQAConfig) -> Gate1Result:
    """Gate 1 over stored bytes; an unreadable sidecar is INVALID_EVIDENCE."""
    try:
        ticks, meta = load_sidecar(episode_dir)
    except SidecarError as error:
        return Gate1Result(
            verdict=Gate1Verdict.INVALID_EVIDENCE,
            findings=(Finding(id="sidecar.unreadable", severity=CRITICAL, message=str(error)),),
            qa_gate_version=cfg.qa_gate_version,
        )
    return evaluate_episode(ticks, meta, cfg)


def gate_record(result: Gate1Result, config_sha256: str) -> dict[str, object]:
    """JSON-ready Gate 1 record of one episode (Table 6 governance fields)."""
    return {
        "schema_version": 1,
        "gate": "gate1.episode_qa",
        "qa_gate_version": result.qa_gate_version,
        "config_sha256": config_sha256,
        "episode_index": result.episode_index,
        "session_id": result.session_id,
        "verdict": str(result.verdict),
        "admitted": result.admitted,
        "trim_start_index": result.trim_start_index,
        "findings": [
            {
                "id": finding.id,
                "severity": str(finding.severity),
                "message": finding.message,
            }
            for finding in result.findings
        ],
        "metrics": dict(sorted(result.metrics.items())),
    }
