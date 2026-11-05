from pathlib import Path

import pytest

from kedalion.bringup.gate1_records import (
    PhotometricConfig,
    apply_lock,
    read_lock,
)
from kedalion.bringup.gate1_sidecar import (
    NS_PER_S,
)
from kedalion.gates.episode_qa import EpisodeQAConfig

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
