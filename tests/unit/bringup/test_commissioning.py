from pathlib import Path

import pytest

from kedalion.bringup.commissioning import read_back, verify, write_registers
from kedalion.safety.registers import RegisterManifest, WritePolicy, load_write_policy

REGISTERS = Path(__file__).resolve().parents[3] / "configs/safety/registers.yaml"
MANIFEST = RegisterManifest(
    role="follower",
    expected={
        "gripper": {"Max_Torque_Limit": 500},
        "shoulder_lift": {"Max_Torque_Limit": 800, "Protection_Time": 100},
    },
)
POLICY = WritePolicy(
    torque_enable_allowed=frozenset({0, 1, 2}),
    eeprom_registers=frozenset({"Max_Torque_Limit", "Protection_Time"}),
)


class RecordingBus:
    def __init__(self, values):
        self.values, self.writes = values, []

    def sync_read(self, register, motors):
        return {m: self.values[register][m] for m in motors}

    def sync_write(self, register, values):
        self.writes.append((register, dict(values)))
        self.values.setdefault(register, {}).update(values)


def test_write_sequence_is_torque_off_then_lock_then_manifest():
    bus = RecordingBus({})
    assert write_registers(bus, MANIFEST, POLICY) == [
        "Torque_Enable",
        "Lock",
        "Max_Torque_Limit",
        "Protection_Time",
    ]
    assert bus.writes[0] == ("Torque_Enable", {"gripper": 0, "shoulder_lift": 0})
    assert bus.writes[1] == ("Lock", {"gripper": 0, "shoulder_lift": 0})
    assert bus.writes[2] == ("Max_Torque_Limit", {"gripper": 500, "shoulder_lift": 800})


def test_forbidden_and_unmeasured_registers_are_refused():
    torque = RegisterManifest(role="follower", expected={"gripper": {"Torque_Enable": 128}})
    with pytest.raises(ValueError, match="Torque_Enable"):
        write_registers(RecordingBus({}), torque, POLICY)
    shipped = RegisterManifest.from_yaml(REGISTERS, "follower")
    with pytest.raises(ValueError, match="TBD-measure"):
        write_registers(RecordingBus({}), shipped, load_write_policy(REGISTERS))


def test_read_back_and_verify_use_the_g5_diff():
    values = {
        "Max_Torque_Limit": {"gripper": 500, "shoulder_lift": 700},
        "Protection_Time": {"shoulder_lift": 100},
    }
    bus = RecordingBus(values)
    assert read_back(bus, MANIFEST) == values
    readback, mismatches = verify(bus, MANIFEST)
    assert readback == values
    assert [(m.motor, m.register, m.kind) for m in mismatches] == [
        ("shoulder_lift", "Max_Torque_Limit", "changed")
    ]


@pytest.mark.parametrize("name", ["leader_left", "leader_right"])
def test_leader_bus_uses_leader_manifest(name, monkeypatch):
    import sys
    from types import SimpleNamespace

    def forbidden():
        raise AssertionError("no device enumeration")

    monkeypatch.setitem(sys.modules, "serial", SimpleNamespace(Serial=None))
    monkeypatch.setitem(
        sys.modules, "serial.tools", SimpleNamespace(list_ports=SimpleNamespace(comports=forbidden))
    )
    from kedalion.lerobot_adapters.block1_hw import _manifest

    actual = _manifest(REGISTERS.parents[2], name, "configs/safety/registers.yaml")
    expected = RegisterManifest.from_yaml(REGISTERS, "leader")
    assert actual.role == "leader"
    assert actual.expected == expected.expected
    assert actual.expected != RegisterManifest.from_yaml(REGISTERS, "follower").expected


def test_owner_procedures_commission_and_read_back_both_leaders():
    root = REGISTERS.parents[2]
    for name in ("docs/protocols/commissioning.md", "docs/plans/IMPLEMENTATION_NOTES.md"):
        text = (root / name).read_text()
        for bus in ("leader_left", "leader_right"):
            assert f"commission-write --bus {bus} --manifest configs/safety/registers.yaml" in text
            assert f"--bus {bus}=configs/safety/registers.yaml" in text
