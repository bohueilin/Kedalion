from pathlib import Path

import pytest

from kedalion.hardware.bus import FakeBus
from kedalion.safety.registers import (
    Mismatch,
    RegisterManifest,
    diff_readback,
    load_write_policy,
    read_registers,
)

REPO = Path(__file__).resolve().parents[2]
REGISTERS = REPO / "configs" / "safety" / "registers.yaml"
MOTORS = [
    "shoulder_pan",
    "shoulder_lift",
    "elbow_flex",
    "wrist_flex",
    "wrist_roll",
    "gripper",
]
# Table 8d guard 7: registers 13, 16, 19, 28, 34, 35, 36, 38, 48 (9/11/31 come from calibration).
GUARD_7 = {
    "Max_Temperature_Limit",
    "Max_Torque_Limit",
    "Unloading_Condition",
    "Protection_Current",
    "Protective_Torque",
    "Protection_Time",
    "Overload_Torque",
    "Over_Current_Protection_Time",
    "Torque_Limit",
}
CALIBRATION = {
    m: {
        "id": i + 1,
        "drive_mode": 0,
        "homing_offset": -12 + i,
        "range_min": 700,
        "range_max": 3300,
    }
    for i, m in enumerate(MOTORS)
}

SMALL = """\
schema_version: 1
motors: [a, b]
write_policy: {torque_enable_allowed: [0, 1, 2], eeprom_registers: [Max_Torque_Limit]}
roles:
  follower:
    all_motors: {Max_Voltage_Limit: 140}
    per_motor:
      a: {Max_Torque_Limit: 800}
      b: {Max_Torque_Limit: 500, Overload_Torque: TBD-measure}
"""


@pytest.fixture
def small(tmp_path: Path) -> RegisterManifest:
    path = tmp_path / "registers.yaml"
    path.write_text(SMALL, encoding="utf-8")
    return RegisterManifest.from_yaml(path, "follower")


def test_shipped_follower_manifest_carries_table_2_values() -> None:
    m = RegisterManifest.from_yaml(REGISTERS, "follower")
    assert m.expected["shoulder_lift"]["Max_Torque_Limit"] == 800
    assert m.expected["elbow_flex"]["Max_Torque_Limit"] == 800
    assert m.expected["shoulder_pan"]["Max_Torque_Limit"] == 700
    assert m.expected["gripper"]["Max_Torque_Limit"] == 500
    assert m.expected["gripper"]["Protective_Torque"] == 0
    assert {m.expected[x]["Max_Voltage_Limit"] for x in MOTORS} == {140}
    assert {m.expected[x]["Min_Voltage_Limit"] for x in MOTORS} == {80}
    assert {m.expected[x]["Unloading_Condition"] for x in MOTORS} == {44}


def test_shipped_leader_manifest_carries_table_2_values() -> None:
    m = RegisterManifest.from_yaml(REGISTERS, "leader")
    assert {m.expected[x]["Max_Voltage_Limit"] for x in MOTORS} == {85}
    assert {m.expected[x]["Unloading_Condition"] for x in MOTORS} == {45}


def test_follower_manifest_covers_table_8d_guard_7() -> None:
    m = RegisterManifest.from_yaml(REGISTERS, "follower").with_calibration(CALIBRATION)
    assert GUARD_7 | {
        "Min_Position_Limit",
        "Max_Position_Limit",
        "Homing_Offset",
    } <= set(m.registers())


def test_matching_readback_reports_only_unmeasured_entries(
    small: RegisterManifest,
) -> None:
    readback = {
        "Max_Voltage_Limit": {"a": 140, "b": 140},
        "Max_Torque_Limit": {"a": 800, "b": 500},
    }
    assert diff_readback(small, readback) == [
        Mismatch("b", "Overload_Torque", "TBD-measure", None, "unmeasured")
    ]


def test_changed_missing_and_unexpected_are_reported(small: RegisterManifest) -> None:
    readback = {
        "Max_Voltage_Limit": {"a": 80, "c": 140},
        "Max_Torque_Limit": {"a": 800, "b": 500},
    }
    assert diff_readback(small, readback) == [
        Mismatch("a", "Max_Voltage_Limit", 140, 80, "changed"),
        Mismatch("b", "Max_Voltage_Limit", 140, None, "missing"),
        Mismatch("b", "Overload_Torque", "TBD-measure", None, "unmeasured"),
        Mismatch("c", "Max_Voltage_Limit", None, 140, "unexpected"),
    ]


def test_shipped_manifest_never_passes_until_measured() -> None:
    m = RegisterManifest.from_yaml(REGISTERS, "follower")
    perfect: dict[str, dict[str, int]] = {}
    for motor, values in m.expected.items():
        for register, value in values.items():
            if value != "TBD-measure":
                perfect.setdefault(register, {})[motor] = value
    assert {mismatch.kind for mismatch in diff_readback(m, perfect)} == {"unmeasured"}


def test_with_calibration_adds_the_three_calibration_registers() -> None:
    m = RegisterManifest.from_yaml(REGISTERS, "follower").with_calibration(CALIBRATION)
    assert m.expected["gripper"]["Homing_Offset"] == -7
    assert m.expected["gripper"]["Min_Position_Limit"] == 700
    assert m.expected["gripper"]["Max_Position_Limit"] == 3300


def test_with_calibration_refuses_other_motors() -> None:
    m = RegisterManifest.from_yaml(REGISTERS, "follower")
    with pytest.raises(ValueError, match="calibration motors differ"):
        m.with_calibration({"shoulder_pan": CALIBRATION["shoulder_pan"]})


def test_read_registers_does_one_sync_read_per_register(
    small: RegisterManifest,
) -> None:
    bus = FakeBus(
        {
            "Max_Voltage_Limit": {"a": 140, "b": 140},
            "Max_Torque_Limit": {"a": 800, "b": 500},
            "Overload_Torque": {"b": 25},
        }
    )
    readback = read_registers(bus, small)
    assert [name for _, name, _ in bus.calls] == [
        "Max_Torque_Limit",
        "Max_Voltage_Limit",
        "Overload_Torque",
    ]
    assert readback["Overload_Torque"] == {"b": 25}


def test_digest_is_stable_and_value_sensitive(small: RegisterManifest) -> None:
    again = RegisterManifest(
        role="follower", expected={k: dict(v) for k, v in small.expected.items()}
    )
    assert again.digest() == small.digest()
    changed = RegisterManifest(
        role="follower", expected={**small.expected, "a": {"Max_Voltage_Limit": 141}}
    )
    assert changed.digest() != small.digest()


def test_unknown_per_motor_name_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "registers.yaml"
    path.write_text(SMALL.replace("      a: {", "      z: {"), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown motors"):
        RegisterManifest.from_yaml(path, "follower")


def test_write_policy_loads_whitelist_and_eeprom_names() -> None:
    policy = load_write_policy(REGISTERS)
    assert policy.torque_enable_allowed == frozenset({0, 1, 2})
    assert "Max_Torque_Limit" in policy.eeprom_registers
    assert "Goal_Position" not in policy.eeprom_registers
    assert "Torque_Limit" not in policy.eeprom_registers
