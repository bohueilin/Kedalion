import shutil
from pathlib import Path

import pytest

from kedalion.bringup.hb_relay import (
    CHECKS_ROW,
    EXPECTED,
    TIMEOUT_ROW,
    arm_refusals,
    board_config,
    host_delay_ms,
    instrument,
    relay_checks,
)
from kedalion.exit_criteria import ExitRecord, write_exit_record

REPO = Path(__file__).resolve().parents[3]
CLEAN = {phase: list(want) if isinstance(want, tuple) else want for phase, want in EXPECTED.items()}
MS = 1_000_000  # ns per ms


def test_a_clean_bench_passes_every_check():
    checks = relay_checks(CLEAN, measured_ms=11_002.0, timeout_ms=11_000, poll_ms=1, step_ms=4.2)
    assert checks == []


def test_a_wrong_phase_and_a_late_relay_are_named():
    seen = CLEAN | {"rearm": ["LATCHED", "CONTACT"], "monitor_closed_after_opening": None}
    checks = relay_checks(seen, measured_ms=11_010.0, timeout_ms=11_000, poll_ms=1, step_ms=4.2)
    assert checks == ["monitor_closed_after_opening", "rearm", "within_configured_timeout"]


def test_instrument_labels_and_resolution():
    assert instrument("phone-video", None, 240.0) == ("phone video at 240 fps", 1000 / 240)
    assert instrument("scope", 0.01, None) == ("scope, 0.01 ms per sample", 0.01)
    with pytest.raises(ValueError, match="--sample-ms"):
        instrument("logic-analyzer", None, None)
    with pytest.raises(ValueError, match="--fps"):
        instrument("phone-video", None, None)


def test_host_delay_runs_from_the_last_hb_write_to_the_timeout_line():
    log = [(1 * MS, "ARMED", "ARM"), (2 * MS, "RUNNING", "HB"), (11_032 * MS, "LATCHED", "TIMEOUT")]
    assert host_delay_ms(log, 30 * MS) == 11_002.0
    assert host_delay_ms(log[:2], 30 * MS) is None
    assert host_delay_ms(log, None) is None


def test_arm_needs_a_supervising_human_and_both_bench_rows(tmp_path):
    (tmp_path / "configs" / "gates").mkdir(parents=True)
    shutil.copy(REPO / "configs/gates/week0.yaml", tmp_path / "configs/gates/week0.yaml")
    assert arm_refusals(tmp_path, " ") == [
        "no supervising human named (S11)",
        f"{CHECKS_ROW}: MISSING",
        f"{TIMEOUT_ROW}: MISSING",
    ]
    for criterion, value, threshold, comparator in (
        (CHECKS_ROW, 0.0, 0.0, "=="),
        (TIMEOUT_ROW, 11_003.0, 10_000.0, ">="),
    ):
        record = ExitRecord(
            criterion=criterion,
            threshold=threshold,
            unit="ms",
            label="computed test",
            measured_value=value,
            run_id="week0-hb-1",
            sha256sums_digest="c" * 64,
            verifier_exit_code=0,
            comparator=comparator,
        )
        write_exit_record(tmp_path, record)
    assert arm_refusals(tmp_path, "R. Roe") == []


def test_the_bench_reads_the_timeout_the_board_runs():
    assert Path(board_config(REPO).__file__) == REPO / "hardware/mcu/board_config.py"
