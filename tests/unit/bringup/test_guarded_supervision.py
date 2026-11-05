from pathlib import Path

from kedalion.bringup.supervision import (
    Level,
    Supervisor,
    SupervisorConfig,
    fault_cleared,
    open_session,
    ready_voltage,
    telemetry_level,
)
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig
from kedalion.safety.machine import ARMED_GUARDS, FAULT_CLEARED, READY_GUARDS, SupervisorMachine
from kedalion.safety.states import State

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


def test_telemetry_levels_follow_s8_and_s14():
    levels = [telemetry_level(temps(c), None, CFG)[0] for c in (49, 50, 55, 60, 65)]
    assert levels == ["NONE", "WARN", "NO_NEW_EPISODE", "PARK", "FAULT"]
    volts = [
        telemetry_level({"Present_Voltage": {"left/gripper": v}}, None, CFG)[0]
        for v in (120, 109, 104, 131)
    ]
    assert volts == ["NONE", "HOLD", "PARK", "PARK"]
    status = [telemetry_level(None, {"left/gripper": s}, CFG)[0] for s in (0, 1, 8, 32, 2)]
    assert status == ["NONE", "FAULT", "FAULT", "PARK", "HOLD"]
    level, reasons = telemetry_level({"Present_Voltage": "ConnectionError: x"}, None, CFG)
    assert (level, reasons) == (Level.HOLD, ["READ_FAIL:Present_Voltage"])
    assert ready_voltage({"Present_Voltage": {"left/gripper": 121}}, CFG)
    assert not ready_voltage({"Present_Voltage": {"left/gripper": 112}}, CFG)
    assert fault_cleared(temps(50), CFG) and not fault_cleared(temps(51), CFG)
    test = CFG.thermal_test(22.0).temperature_c
    assert (test.warn, test.no_new_episode, test.park, test.fault) == (27.0, 27.0, 27.0, 65.0)


def test_supervisor_applies_levels_and_the_deadline_through_the_machine(tmp_path):
    def fresh(name):
        machine = SupervisorMachine(log_path=tmp_path / f"{name}.jsonl")
        open_session(machine, State.TELEOP_RECORD, GUARDS)
        return Supervisor(machine, CFG, LIMITS, LIVENESS)

    park = fresh("park")
    park.observe({"telemetry": temps(61)}, tick=1)
    assert park.state is State.PARKING
    assert "TEMP_HI" in park.reactions[-1]["reason"]
    hold = fresh("hold")
    hold.deadline(0, 3 * SLOT, 3, fresh=True)  # Table 8e row 4: 2 missed ticks keep running
    assert hold.state is State.TELEOP_RECORD
    hold.deadline(0, 4 * SLOT, 4, fresh=True)  # 3 missed ticks
    assert hold.state is State.HOLD
    assert fresh("refusal").episode_start_refusal(temps(55)).startswith("TEMP_HI")
