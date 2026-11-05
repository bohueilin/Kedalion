from pathlib import Path

from kedalion.bringup.supervision import (
    SupervisorConfig,
)
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig
from kedalion.safety.machine import ARMED_GUARDS, FAULT_CLEARED, READY_GUARDS

REPO = Path(__file__).resolve().parents[3]
CFG = SupervisorConfig.from_yaml(REPO / "configs/safety/supervisor.yaml")
LIMITS = LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml")
LIVENESS = LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml")
KEYS = ["left_shoulder_pan.pos", "left_gripper.pos"]
GUARDS = dict.fromkeys(READY_GUARDS | ARMED_GUARDS | {FAULT_CLEARED}, True)
SLOT = 1_000_000_000 // LIVENESS.loop_hz


class Clock:
    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now


def temps(celsius):
    return {"Present_Temperature": {"left/shoulder_pan": celsius, "left/gripper": 30}}


def test_shipped_config_holds_the_s8_temperatures():
    t = CFG.temperature_c
    # Table 8a S8: 50 C warn, 55 C no new episode, 60 C PARK, 65 C FAULT
    assert (t.warn, t.no_new_episode, t.park, t.fault) == (50.0, 55.0, 60.0, 65.0)
    assert t.fault_clear == 50.0  # Table 8a S8: clears at <= 50 C
