from pathlib import Path

import pytest

from kedalion.safety.registers import (
    RegisterManifest,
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
