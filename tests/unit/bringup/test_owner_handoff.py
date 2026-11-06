"""Owner handoff contracts: executable entrypoints and commissioning dependencies."""

import re
from pathlib import Path

NOTES = Path(__file__).resolve().parents[3] / "docs/plans/IMPLEMENTATION_NOTES.md"


def handoff():
    text = NOTES.read_text()
    return text.split("### Owner procedures in dependency order", 1)[1].split(
        "## Run 3 (review findings)", 1
    )[0]


def steps():
    blocks = re.split(r"(?m)^\d+\. \*\*", handoff())[1:]
    assert blocks, "handoff must be one numbered dependency list"
    return blocks


def step_index(fragment):
    return next(i for i, block in enumerate(steps()) if fragment in block.split("**", 1)[0])


def test_one_numbered_list_carries_power_bootstrap_and_session_preconditions():
    text = handoff()
    numbers = [int(n) for n in re.findall(r"(?m)^(\d+)\. \*\*", text)]
    assert numbers == list(range(1, len(numbers) + 1)) and len(numbers) >= 30
    assert "Supplementary protocol procedures" not in text
    preamble = text.split("1. **", 1)[0]
    for required in (
        'export ARCHIVE="$(cd .. && pwd)/Kedalion-evidence-archive"',
        'export SESSION="s-<date>-<letter>"',
        "S2-01-estop-session",
        "S11",
        "S4",
        "before every powered command",
        "after every e-stop press or clean close",
        "bootstrap",
    ):
        assert required in preamble


def test_acceptance_freezes_and_fault_trials_have_a_reachable_order():
    ordered = (
        "Exclusion zone",
        "First servo power",
        "Close Week 0",
        "Payload mass",
        "Calibration and passive mapping",
        "D-06 pose-source",
        "Payload acceptance",
        "EEM sign-off",
        "Factory-value hold",
        "Rest pose",
        "Grasp current",
        "Owner protection values",
        "All four register buses",
        "Cage-pose teleop",
        "Complete S14",
        "S3 drop test",
        "Row-6 bus-loss",
        "Pilot collection",
        "Task 7.50",
        "Task 1 admitted dataset",
        "Task 7.49",
        "Row-2 natural",
        "Twenty row-3 jog",
        "Selected-checkpoint timing",
        "Final SHADOW",
        "Freeze the ExperimentSpec",
        "A/A pilot",
        "Stage A",
    )
    indexes = [step_index(name) for name in ordered]
    assert indexes == sorted(indexes)
    assert step_index("Three-camera codec") > step_index("Camera identities and photometric")
    assert step_index("Camera identities and photometric") > step_index("D-05 camera receipt")


def test_documented_commands_cover_new_records_and_real_cli_flags():
    text = handoff()
    for required in (
        "--bus leader_left --manifest configs/safety/registers.yaml",
        "--bus leader_right --manifest configs/safety/registers.yaml",
        "--bus leader_left=configs/safety/registers.yaml",
        "--bus leader_right=configs/safety/registers.yaml",
        "torque_hw payload-gate",
        "commissioned_peak measure --session-dir",
        "commissioned_peak freeze",
        "selftest slew --profile TELEOP",
        "selftest slew --profile AUTONOMOUS",
        '--slew-work-dir "$ARCHIVE/row2-teleop"',
        '--slew-work-dir "$ARCHIVE/row2-autonomous"',
        "selftest camera-freeze",
        "selftest record --row 5",
        'inference_timing --policy-path "$CHECKPOINT"',
        '--hw-session "$ARCHIVE/sessions/$SESSION/hw_session.json"',
        "prereg freeze",
        "system_profiler SPUSBHostDataType > ssd_link.txt",
        "--attach backup.txt",
        "hardware/bom/README.md",
        "hardware/wiring/README.md",
    ):
        assert required in text
    assert "checkpoints/last" not in text
    assert "runs without the D-08 heartbeat" not in text
    assert "timer idle" not in text


def test_all_owner_records_and_source_specific_limits_are_retained():
    text = handoff()
    for record in (
        "block1-00a-pose-source-bench",
        "block1-00b-payload-gate",
        "block1-00-eem-freeze",
        "block1-01-calibration",
        "block1-02-register-readback",
        "block1-06-cage-acceptance",
        "block1-17-commissioned-peak",
        "8e-row2-01-slew-limiter",
        "8e-row3-01-virtual-cage",
        "8e-row4-01-deadline-watchdog",
        "8e-row5-01-camera-freeze",
        "8e-row6-01-servo-bus-loss",
        "8e-row7-01-policy-process-death",
        "8e-row8-01-control-process-death",
        "8e-row9-01-thermal-guard",
        "8e-row10-01-gripper-pinch",
        "S3-01-drop-test",
        "S4-01-exclusion-zone",
        "S5-01-payload-mass",
        "S14-01-power-bringup",
    ):
        assert record in text
    for required in (
        "factory protection values",
        "20 sessions",
        "outside the 0.55 m",
        "10,000 ticks",
        "more than 15 clamped ticks in 1 s",
        "10 consecutive",
        "after LeRobot's one retry",
        "writes no further goals",
    ):
        assert required in text


def test_camera_receipt_repeats_do_not_overwrite_pass_and_codec_sums_three_streams():
    text = handoff()
    for required in (
        '--root "$UNIT_ROOT"',
        "lerobot-find-cameras opencv",
        "uvc.device_list()",
        "lock_camera",
        "read_camera",
        "cfg.lock(name)",
        "sum(p.stat().st_size for p in videos)",
        "len(videos) == 3",
        "300 * measured_bytes",
        "fourcc_reported",
        "unverified",
    ):
        assert required in text


def test_week0_bus_commands_establish_s2_after_the_bootstrap_test():
    block = steps()[step_index("Week-0 firmware")]
    assert block.index("week0_hw estop") < block.index("week0_hw firmware")
    assert '--session-dir "$ARCHIVE/sessions/$SESSION"' in block
