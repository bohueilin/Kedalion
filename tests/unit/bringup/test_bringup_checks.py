from pathlib import Path

import pytest

from kedalion.bringup.checks import (
    bus_bench_report,
    firmware_census,
    p999_criterion,
    serial_timeouts_s,
    soak_checks,
    velocity_unit_report,
)
from kedalion.bringup.config import Week0Config
from kedalion.bringup.timing import LoopReport, Summary
from kedalion.exit_criteria import ExitRecord, write_exit_record
from kedalion.safety.liveness import LivenessConfig

REPO = Path(__file__).resolve().parents[3]
CFG = Week0Config.from_yaml(REPO / "configs/bringup/week0.yaml")
LIVENESS = LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml")


def test_firmware_census_counts_distinct_versions():
    same = {"follower_left": {"shoulder_pan": (3, 10), "gripper": (3, 10)}}
    assert firmware_census(same) == {"motors": 2, "distinct": 1, "versions": {"3.10": 2}}
    mixed = {"a": {"m1": (3, 10)}, "b": {"m1": (3, 9)}}
    assert firmware_census(mixed)["distinct"] == 2


def test_bus_bench_report():
    cycles = [{"follower_left": 1_000_000 + k, "follower_right": 1_200_000} for k in range(99)]
    cycles.append({"follower_left": None, "follower_right": 1_300_000})
    report = bus_bench_report(cycles, ["follower_left", "follower_right"], CFG.bus, LIVENESS)
    assert report["failures"] == {"follower_left": 1, "follower_right": 0}
    assert report["per_bus"]["follower_right"]["p999"] == pytest.approx(1.3)
    assert report["per_bus"]["follower_right"]["serial_timeout_ms"] == 10.0
    assert report["pair_ms"]["n"] == 99
    assert report["pair_ms"]["p99"] == pytest.approx(2.200098)


def summary(p99):
    return Summary(n=100, p50=p99, p99=p99, p999=p99, max=p99)


def test_soak_checks():
    good = LoopReport(18000, summary(35.0), summary(1.0), 0.001, {"wrist_left": summary(30.0)})
    assert all(soak_checks(good, CFG.soak, 30, crashed=False).values())
    bad = LoopReport(18000, summary(45.0), summary(1.0), 0.05, {"wrist_left": summary(41.0)})
    assert soak_checks(bad, CFG.soak, 30, crashed=True) == {
        "completed_without_exception": False,
        "period_p99": False,
        "overrun_fraction": False,
        "camera_age_p99_wrist_left": False,
    }


def p999_record(bus, p999_ms, verifier_exit_code=0):
    return ExitRecord(
        criterion=p999_criterion(bus),
        threshold="TBD-measure",
        unit="ms",
        label="TBD-measure appendix Table 5 healthy p99.9",
        measured_value=p999_ms,
        run_id="week0-bench-1",
        sha256sums_digest="c" * 64,
        verifier_exit_code=verifier_exit_code,
    )


def test_serial_timeouts_come_from_the_row15_records(tmp_path):
    write_exit_record(tmp_path, p999_record("follower_left", 1.3))
    write_exit_record(tmp_path, p999_record("follower_right", 5.0))
    timeouts = serial_timeouts_s(tmp_path, LIVENESS, ["follower_left", "follower_right"])
    assert timeouts == {
        "follower_left": pytest.approx(0.010),
        "follower_right": pytest.approx(0.015),
    }
    with pytest.raises(FileNotFoundError):
        serial_timeouts_s(tmp_path, LIVENESS, ["leader_left"])
    write_exit_record(tmp_path, p999_record("leader_left", 1.0, verifier_exit_code=1))
    with pytest.raises(ValueError, match="INVALID_EVIDENCE"):
        serial_timeouts_s(tmp_path, LIVENESS, ["leader_left"])


def test_velocity_unit_report_unwraps_the_seam():
    # 341 step/s for 1 s in 30 samples, crossing raw 4095 -> 0; Present_Velocity reads 341
    samples = [
        (k * 1_000_000_000 // 29, (3900 + round(341 * k / 29)) % 4096, 341) for k in range(30)
    ]
    report = velocity_unit_report(samples)
    assert report["travel_steps"] == 341
    assert report["slope_step_s"] == pytest.approx(341.0)
    assert report["ratio"] == pytest.approx(1.0)
    with pytest.raises(ValueError, match="no motion"):
        velocity_unit_report([(0, 100, 0), (1_000_000_000, 100, 0)])
