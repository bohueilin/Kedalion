import fcntl
import termios

from kedalion.lerobot_adapters.feetech_bus import (
    SO101_MOTORS,
    LeRobotMotorBus,
    apply_serial_timeout,
)


class InnerBus:
    def __init__(self):
        self.calls = []

    def sync_read(self, register, motors, *, normalize=True, num_retry=0):
        self.calls.append(("read", register, tuple(motors), normalize))
        return {m: 7.0 for m in motors}

    def sync_write(self, register, values, *, normalize=True, num_retry=0):
        self.calls.append(("write", register, dict(values), normalize))


def test_adapter_reads_and_writes_raw_values():
    inner = InnerBus()
    bus = LeRobotMotorBus(inner)
    assert bus.sync_read("Max_Torque_Limit", ["gripper"]) == {"gripper": 7}
    bus.sync_write("Torque_Enable", {"gripper": 0})
    assert inner.calls == [
        ("read", "Max_Torque_Limit", ("gripper",), False),
        ("write", "Torque_Enable", {"gripper": 0}, False),
    ]


def test_so101_motor_ids():
    assert list(SO101_MOTORS.values()) == [1, 2, 3, 4, 5, 6]


def test_serial_timeout_replaces_lerobots_packet_timeout_and_locks_the_port(monkeypatch):
    ioctls = []
    monkeypatch.setattr(fcntl, "ioctl", lambda fd, op: ioctls.append((fd, op)))

    class Serial:  # pyserial's Serial as the SDK's PortHandler.ser holds it
        def fileno(self):
            return 7

    class PortHandler:  # the scservo_sdk PortHandler fields lerobot's patch touches
        packet_start_time, packet_timeout, ser = 0.0, 0.0, Serial()

        def getCurrentTime(self):  # noqa: N802 (SDK name)
            return 123.0

        def setPacketTimeout(self, packet_length):  # noqa: N802 (lerobot's wire time + 50 ms)
            self.packet_timeout = 0.1 * packet_length + 50

    class Bus:
        port_handler = PortHandler()

    bus = Bus()
    apply_serial_timeout(bus, 0.015)
    bus.port_handler.setPacketTimeout(48)
    assert (bus.port_handler.packet_start_time, bus.port_handler.packet_timeout) == (123.0, 15.0)
    assert ioctls == [(7, termios.TIOCEXCL)]  # design 3.5: the supervisor owns the port
