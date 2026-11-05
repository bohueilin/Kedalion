from pathlib import Path

import pytest

from kedalion.bringup.gate1_records import (
    PhotometricConfig,
    apply_lock,
    baseline_wait_s,
    count_in_window,
    encoder_mismatch,
    read_lock,
)
from kedalion.bringup.gate1_sidecar import (
    BASELINE_S,
    NS_PER_S,
)
from kedalion.gates.episode_qa import EpisodeQAConfig
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot

REPO = Path(__file__).resolve().parents[3]
QA = EpisodeQAConfig.from_yaml(REPO / "configs/gates/episode_qa.yaml")
DIGEST = "a" * 64
FPS = 30
STEP_NS = NS_PER_S // (FPS * 5)  # SidecarRobot reads the clock 5 times per tick: 1/30 s a tick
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
