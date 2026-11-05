import copy
from pathlib import Path

import pytest
import yaml

from kedalion.bringup.session_registers import (
    SessionModes,
    after_connect,
    change_mode,
)
from kedalion.hardware.bus import FakeBus
from kedalion.safety.registers import RegisterManifest, WritePolicy, load_write_policy

REGISTERS = Path(__file__).resolve().parents[3] / "configs/safety/registers.yaml"
MOTORS = ["gripper", "shoulder_lift"]
MANIFEST = RegisterManifest(
    role="follower",
    expected={
        "gripper": {"Protection_Current": 300, "Overload_Torque": 40, "Max_Temperature_Limit": 70},
        "shoulder_lift": {"Max_Temperature_Limit": 70},
    },
)
POLICY = WritePolicy(
    torque_enable_allowed=frozenset({0, 1, 2}),
    eeprom_registers=frozenset({"Protection_Current", "Overload_Torque", "Max_Temperature_Limit"}),
)
MODES = SessionModes(
    {
        mode: {
            "Acceleration": acc,
            "Goal_Velocity": 341,
            "Torque_Limit": {"gripper": 400, "shoulder_lift": 800},
        }
        for mode, acc in (("TELEOP", 254), ("AUTONOMOUS", 100), ("PARK", 20), ("RECOVERY", 20))
    }
)


def connected_bus(**overrides):
    """Registers as lerobot 0.6.1 leaves them after connect(): torque on, Lock 1, gripper
    Protection_Current 250 and Overload_Torque 25 (facts-lerobot.md 3.1)."""
    registers = {
        "Protection_Current": {"gripper": 250},
        "Overload_Torque": {"gripper": 25},
        "Max_Temperature_Limit": {"gripper": 70, "shoulder_lift": 70},
        "Torque_Enable": dict.fromkeys(MOTORS, 1),
        "Lock": dict.fromkeys(MOTORS, 1),
        "Present_Position": {"gripper": 2100, "shoulder_lift": 1500},
        "Acceleration": dict.fromkeys(MOTORS, 254),
        "Goal_Velocity": dict.fromkeys(MOTORS, 0),
        "Torque_Limit": dict.fromkeys(MOTORS, 1000),
    }
    registers.update(overrides)
    return FakeBus(registers)


def test_after_connect_puts_back_lerobot_overwrites_then_writes_the_mode():
    bus = connected_bus()
    check = after_connect(bus, MANIFEST, POLICY, MODES, "AUTONOMOUS")
    assert check.rewritten == {
        "Overload_Torque": {"gripper": 40},
        "Protection_Current": {"gripper": 300},
    }
    assert check.mismatches == []
    writes = [(name, values) for kind, name, values in bus.calls if kind == "write"]
    assert [name for name, _ in writes] == [
        "Torque_Enable",
        "Lock",
        "Overload_Torque",
        "Protection_Current",
        "Goal_Position",
        "Torque_Enable",
        "Lock",
        "Acceleration",
        "Goal_Velocity",
        "Torque_Limit",
    ]
    assert writes[4][1] == {"gripper": 2100, "shoulder_lift": 1500}
    assert writes[5][1] == {"gripper": 1, "shoulder_lift": 1}
    assert check.readback["Acceleration"] == {"gripper": 100, "shoulder_lift": 100}


def test_registers_lerobot_does_not_write_are_reported_not_rewritten():
    bus = connected_bus(Max_Temperature_Limit={"gripper": 65, "shoulder_lift": 70})
    bus.registers["Protection_Current"]["gripper"] = 300
    bus.registers["Overload_Torque"]["gripper"] = 40
    check = after_connect(bus, MANIFEST, POLICY, MODES, "TELEOP")
    assert check.rewritten == {}
    assert bus.writes("Torque_Enable") == []
    assert [(m.motor, m.register, m.kind) for m in check.mismatches] == [
        ("gripper", "Max_Temperature_Limit", "changed")
    ]


def test_shipped_modes_follow_d09_and_refuse_while_unmeasured():
    modes = SessionModes.from_yaml(REGISTERS)
    assert {m: modes.modes[m]["Acceleration"] for m in modes.modes} == {
        "TELEOP": 254,
        "AUTONOMOUS": 100,
        "PARK": 20,
        "RECOVERY": 20,
    }
    assert {modes.modes[m][r] for m in modes.modes for r in ("Goal_Velocity", "Torque_Limit")} == {
        "TBD-measure"
    }
    bus = connected_bus()
    shipped = RegisterManifest.from_yaml(REGISTERS, "follower")
    with pytest.raises(ValueError, match="TBD-measure"):
        after_connect(bus, shipped, load_write_policy(REGISTERS), modes, "TELEOP")
    assert bus.calls == []


def test_change_mode_writes_and_reads_back_the_session_registers():
    bus = connected_bus()
    assert change_mode(bus, MODES, "PARK", MOTORS) == []
    assert bus.registers["Acceleration"] == {"gripper": 20, "shoulder_lift": 20}

    class DropsAcceleration(FakeBus):
        def sync_write(self, register, values):
            if register != "Acceleration":
                super().sync_write(register, values)

    stuck = DropsAcceleration(connected_bus().registers)
    mismatches = change_mode(stuck, MODES, "PARK", MOTORS)
    assert [(m.motor, m.register, m.expected, m.observed) for m in mismatches] == [
        ("gripper", "Acceleration", 20, 254),
        ("shoulder_lift", "Acceleration", 20, 254),
    ]


def test_session_modes_refuse_acceleration_below_10_and_goal_velocity_0(tmp_path):
    shipped = yaml.safe_load(REGISTERS.read_text(encoding="utf-8"))
    assert SessionModes.from_yaml(REGISTERS).modes["PARK"]["Acceleration"] == 20
    for register, floor in (("Acceleration", "below 10"), ("Goal_Velocity", "below 1")):
        broken = copy.deepcopy(shipped)
        broken["session_modes"]["PARK"][register] = 0  # Table 2: 0 means maximum
        path = tmp_path / f"{register}.yaml"
        path.write_text(yaml.safe_dump(broken), encoding="utf-8")
        with pytest.raises(ValueError, match=floor):
            SessionModes.from_yaml(path)
