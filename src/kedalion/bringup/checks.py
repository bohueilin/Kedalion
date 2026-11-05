"""Multi-condition Week-0 rows: firmware census, bus benchmark, soak checks, velocity unit.

The serial timeout rule max(floor, factor x healthy p99.9) and its two numbers live in G5's
configs/safety/liveness.yaml (appendix Table 5); the bench applies G5's serial_timeout_s, and
the Block-1 drivers read each bus's p99.9 back from its row-15 record (serial_timeouts_s).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from itertools import pairwise
from pathlib import Path

from kedalion.bringup.config import Bus, Soak
from kedalion.bringup.timing import NS_PER_MS, LoopReport, summarize
from kedalion.exit_criteria import exit_record_path, load_exit_record
from kedalion.safety.liveness import LivenessConfig, serial_timeout_s
from kedalion.safety.units import RESOLUTION

MS_PER_S = 1000.0  # unit conversion
NS_PER_S = 1_000_000_000  # unit conversion
STEPS_PER_TURN = RESOLUTION + 1  # 12-bit encoder, raw 0..4095 (appendix Table 1.11)


def p999_criterion(bus: str) -> str:
    """Row-15 record that keeps one bus's healthy sync_read p99.9 (ms)."""
    return f"week0-15-p999-{bus.replace('_', '-')}"


def firmware_census(readings: Mapping[str, Mapping[str, tuple[int, int]]]) -> dict:
    """readings: bus -> motor -> (Firmware_Major_Version, Firmware_Minor_Version)."""
    versions = Counter(
        f"{major}.{minor}" for motors in readings.values() for major, minor in motors.values()
    )
    return {
        "motors": sum(versions.values()),
        "distinct": len(versions),
        "versions": dict(sorted(versions.items())),
    }


def bus_bench_report(
    cycles: Sequence[Mapping[str, int | None]],
    pair: Sequence[str],
    cfg: Bus,
    liveness: LivenessConfig,
) -> dict:
    """cycles: one dict per cycle, bus -> sync_read duration in ns (None = failed read)."""
    buses = sorted({name for cycle in cycles for name in cycle})
    failures = {b: sum(cycle.get(b) is None for cycle in cycles) for b in buses}
    per_bus = {}
    for b in buses:
        stats = summarize([cycle[b] / NS_PER_MS for cycle in cycles if cycle.get(b) is not None])
        per_bus[b] = {
            **stats.__dict__,
            "serial_timeout_ms": serial_timeout_s(liveness, stats.p999 / MS_PER_S) * MS_PER_S,
        }
    pair_ms = [
        sum(cycle[b] for b in pair) / NS_PER_MS
        for cycle in cycles
        if all(cycle.get(b) is not None for b in pair)
    ]
    return {
        "cycles": len(cycles),
        "failures": failures,
        "per_bus": per_bus,
        "pair": list(pair),
        "pair_ms": summarize(pair_ms).__dict__,
    }


def soak_checks(report: LoopReport, cfg: Soak, camera_fps: int, crashed: bool) -> dict[str, bool]:
    """Table 6 loop and camera-age rows applied to a soak run."""
    t_cam_ms = 1000.0 / camera_fps
    checks = {
        "completed_without_exception": not crashed,
        "period_p99": report.period_ms.p99 <= cfg.period_p99_ms_max,
        "overrun_fraction": report.overrun_fraction <= cfg.overrun_fraction_max,
    }
    for name, ages in report.camera_age_ms.items():
        checks[f"camera_age_p99_{name}"] = ages.p99 <= cfg.camera_age_p99_factor * t_cam_ms
    return checks


def serial_timeouts_s(
    root: Path, liveness: LivenessConfig, buses: Iterable[str]
) -> dict[str, float]:
    """Table 5 serial timeout per bus from its row-15 p99.9 record. A missing record raises
    FileNotFoundError; one whose evidence did not verify (INVALID_EVIDENCE) raises ValueError."""
    timeouts = {}
    for bus in buses:
        record = load_exit_record(exit_record_path(root, p999_criterion(bus)))
        if record.outcome != "RECORDED" or record.unit != "ms":
            raise ValueError(
                f"{record.criterion}: {record.outcome} {record.unit}, need RECORDED ms"
            )
        timeouts[bus] = serial_timeout_s(liveness, record.measured_value / MS_PER_S)
    return timeouts


def velocity_unit_report(samples: Sequence[tuple[int, int, int]]) -> dict:
    """Week-0 unit check of Table 2 addr 46/58: samples (t_ns, Present_Position, Present_Velocity)
    raw, taken while wrist_roll turns by hand with torque off. The speed measured from the
    unwrapped position over time is compared with the mean Present_Velocity; a ratio near 1
    means the velocity registers count encoder steps per second."""
    if len(samples) < 2:
        raise ValueError("need at least two samples")
    travel = 0
    for (_, before, _), (_, after, _) in pairwise(samples):
        step = (after - before) % STEPS_PER_TURN
        travel += step - STEPS_PER_TURN if step > STEPS_PER_TURN // 2 else step
    duration_s = (samples[-1][0] - samples[0][0]) / NS_PER_S
    if travel == 0 or duration_s <= 0:
        raise ValueError("no motion measured; turn wrist_roll steadily during the capture")
    slope = travel / duration_s
    reported = sum(v for _, _, v in samples) / len(samples)
    return {
        "samples": len(samples),
        "duration_s": duration_s,
        "travel_steps": travel,
        "slope_step_s": slope,
        "present_velocity_mean": reported,
        "ratio": reported / slope,
    }
