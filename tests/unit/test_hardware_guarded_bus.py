from pathlib import Path

import pytest

from kedalion.hardware.bus import FakeBus
from kedalion.hardware.guarded_bus import GuardedBus, WriteRefused
from kedalion.safety.registers import load_write_policy

REPO = Path(__file__).resolve().parents[2]
POLICY = load_write_policy(REPO / "configs" / "safety" / "registers.yaml")


def make(torque: int = 0, lock: int = 0) -> tuple[FakeBus, GuardedBus]:
    inner = FakeBus(
        {
            "Torque_Enable": {"a": torque, "b": 0},
            "Lock": {"a": lock, "b": 0},
            "Max_Torque_Limit": {"a": 1000, "b": 1000},
        }
    )
    return inner, GuardedBus(inner, POLICY)


@pytest.mark.parametrize("value", [0, 1, 2])
def test_whitelisted_torque_values_pass(value: int) -> None:
    inner, bus = make()
    bus.sync_write("Torque_Enable", {"a": value})
    assert inner.writes("Torque_Enable") == [{"a": value}]


def test_torque_enable_128_never_reaches_the_bus() -> None:
    inner, bus = make()
    with pytest.raises(WriteRefused, match=r"\[128\] are outside the whitelist \[0, 1, 2\]"):
        bus.sync_write("Torque_Enable", {"a": 1, "b": 128})
    assert inner.writes("Torque_Enable") == []


def test_eeprom_write_outside_commissioning_is_refused() -> None:
    inner, bus = make()
    with pytest.raises(WriteRefused, match="only inside commissioning"):
        bus.sync_write("Max_Torque_Limit", {"a": 800})
    assert inner.writes("Max_Torque_Limit") == []


def test_commissioning_with_torque_off_and_lock_zero_allows_eeprom_writes() -> None:
    inner, bus = make()
    with bus.commissioning(["a", "b"]):
        bus.sync_write("Max_Torque_Limit", {"a": 800, "b": 700})
    assert inner.registers["Max_Torque_Limit"] == {"a": 800, "b": 700}
    with pytest.raises(WriteRefused):
        bus.sync_write("Max_Torque_Limit", {"a": 800})


@pytest.mark.parametrize(("torque", "lock"), [(1, 0), (0, 1)])
def test_commissioning_refuses_torque_on_or_lock_set(torque: int, lock: int) -> None:
    _, bus = make(torque=torque, lock=lock)
    with pytest.raises(WriteRefused, match="not on a"), bus.commissioning(["a", "b"]):
        pass


def test_an_exception_inside_commissioning_closes_the_window() -> None:
    _, bus = make()
    with pytest.raises(RuntimeError), bus.commissioning(["a"]):
        raise RuntimeError("bench aborted")
    with pytest.raises(WriteRefused):
        bus.sync_write("Max_Torque_Limit", {"a": 800})


def test_sram_goal_writes_pass_and_reads_pass_through() -> None:
    inner, bus = make()
    bus.sync_write("Goal_Position", {"a": 2048})
    assert inner.writes("Goal_Position") == [{"a": 2048}]
    assert bus.sync_read("Lock", ["a"]) == {"a": 0}


def test_commissioning_permission_is_limited_to_its_named_motors() -> None:
    inner, bus = make()
    with bus.commissioning(["a"]):
        with pytest.raises(WriteRefused, match="outside commissioning motor set"):
            bus.sync_write("Max_Torque_Limit", {"a": 800, "b": 700})
    assert inner.writes("Max_Torque_Limit") == []


@pytest.mark.parametrize("register", ["Torque_Enable", "Lock"])
def test_every_eeprom_write_rechecks_torque_off_and_lock_zero(register: str) -> None:
    inner, bus = make()
    with bus.commissioning(["a", "b"]):
        bus.sync_write("Max_Torque_Limit", {"a": 800})
        bus.sync_write(register, {"a": 1})
        with pytest.raises(WriteRefused, match="not on a"):
            bus.sync_write("Max_Torque_Limit", {"a": 700})
    assert inner.writes("Max_Torque_Limit") == [{"a": 800}]
