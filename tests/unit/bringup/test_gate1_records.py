import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from kedalion.bringup.gate1_records import (
    PhotometricConfig,
    apply_lock,
    baseline_wait_s,
    count_in_window,
    encoder_mismatch,
    grey_level,
    photometric_lock,
    read_lock,
)
from kedalion.bringup.gate1_sidecar import (
    BASELINE_S,
    NS_PER_S,
    episode_meta,
    gate1_episode,
    gate1_ticks,
)
from kedalion.gates.episode_qa import EpisodeQAConfig, fill_pilot_thresholds
from kedalion.gates.verdicts import Gate1Verdict
from kedalion.lerobot_adapters.feetech_bus import SO101_MOTORS
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot

REPO = Path(__file__).resolve().parents[3]
QA = EpisodeQAConfig.from_yaml(REPO / "configs/gates/episode_qa.yaml")
DIGEST = "a" * 64
FPS = 30
STEP_NS = 500_000  # fake bus, camera and writer clock advance within each scheduled slot
LOCK = {"Auto Exposure Mode": 1, "Absolute Exposure Time": 120, "Gain": 4}


class Control:
    def __init__(self, fails=False):
        self._value, self._fails = None, fails

    @property
    def value(self):
        return None if self._fails else self._value

    @value.setter
    def value(self, value):
        self._value = value


def record_episode(
    tmp_path, fake_bimanual, step_clock, baseline=True, ticks=60, periods=(FPS, FPS)
):
    """SidecarRobot over the fakes: 60 ticks at 30 fps, shoulder_pan moves 20 deg then holds."""

    # Exercise the writer's readRx hook just as GroupSyncRead does for both six-motor buses.
    class Bus:
        def __init__(self):
            self.motors = {name: SimpleNamespace(id=i) for name, i in SO101_MOTORS.items()}
            self.packet_handler = SimpleNamespace(readRx=lambda *_: ([0], 0, 0))

        def sync_read(self, register, **kwargs):
            for motor in self.motors.values():
                self.packet_handler.readRx(None, motor.id, 1)
            value = {"Present_Temperature": 31, "Present_Voltage": 121}.get(register, 0)
            return dict.fromkeys(self.motors, value)

    fake_bimanual.left_arm.bus, fake_bimanual.right_arm.bus = Bus(), Bus()
    original = fake_bimanual.get_observation

    def observe():
        for arm in (fake_bimanual.left_arm, fake_bimanual.right_arm):
            arm.bus.sync_read("Present_Position")
        return original()

    fake_bimanual.get_observation = observe
    step_clock.step = STEP_NS
    robot = SidecarRobot(
        fake_bimanual,
        *periods,
        ["Present_Temperature", "Present_Voltage", "Present_Current"],
        clock=step_clock,
    )
    if baseline:
        robot.read_telemetry()
    step_clock.now += (BASELINE_S + 1) * NS_PER_S
    path = tmp_path / "episode_000000.jsonl"
    robot.open_sidecar(path, "record", 0)
    robot.start_capture(FPS, fixed_grid=True)
    origin = step_clock.now
    camera = fake_bimanual.cameras["wrist_left"]
    for k in range(ticks):
        scheduled = origin + k * NS_PER_S // FPS
        step_clock.now = scheduled
        robot.set_capture_slot(k, scheduled, scheduled)
        fake_bimanual.positions["left_shoulder_pan.pos"] = float(min(k, 20))
        camera.latest_timestamp = step_clock.now / NS_PER_S
        camera.latest_frame = np.full((4, 4, 3), k, dtype=np.uint8)
        robot.get_observation()
        robot.send_action(
            {"left_shoulder_pan.pos": float(min(k + 1, 20)), "left_gripper.pos": 10.0}
        )
    robot.finish_capture()
    robot.close_sidecar()
    return [json.loads(line) for line in path.read_text().splitlines()], robot


def session_records(robot, decoded=60):
    controls = {name: Control() for name in LOCK}
    readback = apply_lock(controls, LOCK)
    dark, bright = np.full((48, 64, 3), 60.0), np.full((48, 64, 3), 118.0)
    roi = (8, 8, 56, 40)
    lock = photometric_lock(
        LOCK, readback, (100.0, 200.0), (grey_level(dark, roi), grey_level(bright, roi))
    )
    stamps = [k / FPS for k in range(decoded)]
    return {
        "episode_index": 0,
        "session_id": "s-1",
        "task": "towel_fold",
        "fps": FPS,
        "camera_fps": {"wrist_left": FPS},
        "calibration_sha256": {"kd_follower_left": DIGEST},
        "dataset_calibration_sha256": {"kd_follower_left": DIGEST},
        "telemetry_log": robot.telemetry_log,
        "photometric_locks": {"wrist_left": lock},
        "encoder_dropped_frames": encoder_mismatch(
            60, {"wrist_left": count_in_window(stamps, 0.0, 2.0, FPS)}
        ),
    }


def gate1(raw, fields, out):
    """Gate 1 through the real converter, pilot thresholds filled from this episode (Table 6)."""
    pilot = (gate1_ticks(raw, FPS, ["wrist_left"]), episode_meta(raw, **fields))
    return gate1_episode(raw, out, fill_pilot_thresholds(QA, [pilot]), **fields)


def test_clean_episode_with_all_records_passes_gate1(tmp_path, fake_bimanual, step_clock):
    raw, robot = record_episode(tmp_path, fake_bimanual, step_clock)
    result = gate1(raw, session_records(robot), tmp_path / "gate1")
    assert result.verdict is Gate1Verdict.PASS
    assert [f.id for f in result.findings] == ["motion.velocity_prior"]


@pytest.mark.parametrize(
    ("drop", "finding_id"),
    [
        ("photometric_locks", "photometric.missing"),
        ("encoder_dropped_frames", "encoder.missing"),
        ("thermal_baseline", "thermal.keys"),
    ],
)
def test_each_missing_record_is_invalid_evidence(
    tmp_path, fake_bimanual, step_clock, drop, finding_id
):
    raw, robot = record_episode(
        tmp_path, fake_bimanual, step_clock, baseline=drop != "thermal_baseline"
    )
    fields = session_records(robot)
    fields.pop(drop, None)
    result = gate1_episode(raw, tmp_path / "gate1", QA, **fields)
    assert result.verdict is Gate1Verdict.INVALID_EVIDENCE
    assert finding_id in {f.id for f in result.findings}


def test_decode_mismatch_and_failed_readback_hold_the_episode(tmp_path, fake_bimanual, step_clock):
    raw, robot = record_episode(tmp_path, fake_bimanual, step_clock)
    fields = session_records(robot, decoded=59)
    controls = {name: Control(fails=name == "Gain") for name in LOCK}
    readback = apply_lock(controls, LOCK)
    assert readback == {"Auto Exposure Mode": 1, "Absolute Exposure Time": 120}
    fields["photometric_locks"] = {"wrist_left": photometric_lock(LOCK, readback, (1, 2), (1, 2))}
    result = gate1(raw, fields, tmp_path / "gate1")
    assert result.verdict is Gate1Verdict.HOLD
    assert {"encoder.drops", "photometric.readback"} <= {f.id for f in result.findings}


def test_lock_helpers_and_shipped_config():
    controls = {"Gain": Control()}
    with pytest.raises(KeyError, match="Auto Exposure Mode"):
        apply_lock(controls, LOCK)
    assert read_lock(controls, ["Gain", "Missing"]) == {}
    config = PhotometricConfig.from_yaml(REPO / "configs/data/photometric.yaml")
    assert sorted(config.cameras) == ["overhead", "wrist_left", "wrist_right"]
    assert list(config.cameras["wrist_left"].controls)[0] == "Auto Exposure Mode"
    with pytest.raises(ValueError, match="TBD-measure"):
        config.lock("overhead")


def test_baseline_wait_and_decode_window(fake_bimanual, step_clock):
    robot = SidecarRobot(fake_bimanual, 1, FPS, ["Present_Temperature"], clock=step_clock)
    assert baseline_wait_s(robot.telemetry_log, 0) == BASELINE_S
    reading = robot.read_telemetry()
    assert reading["Present_Temperature"]["left/shoulder_pan"] == 31
    start = robot.telemetry_log[0][0]
    assert baseline_wait_s(robot.telemetry_log, start + 15 * NS_PER_S) == BASELINE_S - 15
    assert baseline_wait_s(robot.telemetry_log, start + BASELINE_S * NS_PER_S) == 0.0
    stamps = [k / FPS for k in range(90)]  # one file holding episodes of 30 and 60 frames
    assert count_in_window(stamps, 0.0, 1.0, FPS) == 30
    assert count_in_window(stamps, 1.0, 3.0, FPS) == 60
    assert count_in_window(stamps[:45] + stamps[46:], 1.0, 3.0, FPS) == 59
    assert encoder_mismatch(60, {"wrist_left": 59, "overhead": 60}) == {
        "wrist_left": 1,
        "overhead": 0,
    }
