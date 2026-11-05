import pytest

from kedalion.hardware.bus import FakeBus, MotorBus


def make_bus(**kwargs: bool) -> FakeBus:
    return FakeBus(
        {"Present_Position": {"a": 2048, "b": 1000}, "Torque_Enable": {"a": 1, "b": 1}},
        **kwargs,
    )


def test_fake_bus_satisfies_the_protocol() -> None:
    bus: MotorBus = make_bus()
    assert bus.sync_read("Present_Position", ["a"]) == {"a": 2048}


def test_reads_and_writes_are_recorded_in_order() -> None:
    bus = make_bus()
    bus.sync_read("Present_Position", ["a", "b"])
    bus.sync_write("Goal_Position", {"a": 2050})
    assert bus.calls == [
        ("read", "Present_Position", {"a": 2048, "b": 1000}),
        ("write", "Goal_Position", {"a": 2050}),
    ]
    assert bus.writes("Goal_Position") == [{"a": 2050}]


def test_absent_motor_read_raises_connection_error() -> None:
    bus = make_bus()
    bus.absent.add("b")
    with pytest.raises(ConnectionError, match="no status packet from b"):
        bus.sync_read("Present_Position", ["a", "b"])


def test_write_to_an_absent_motor_is_silently_lost() -> None:
    bus = make_bus()
    bus.absent.add("b")
    bus.sync_write("Torque_Enable", {"a": 0, "b": 0})
    assert bus.registers["Torque_Enable"] == {"a": 0, "b": 1}


def test_track_goal_moves_present_position() -> None:
    bus = make_bus(track_goal=True)
    bus.sync_write("Goal_Position", {"a": 2100})
    assert bus.sync_read("Present_Position", ["a"]) == {"a": 2100}


def test_without_track_goal_present_position_stays() -> None:
    bus = make_bus()
    bus.sync_write("Goal_Position", {"a": 2100})
    assert bus.sync_read("Present_Position", ["a"]) == {"a": 2048}
