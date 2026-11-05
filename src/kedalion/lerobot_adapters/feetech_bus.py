"""kedalion.hardware.bus.MotorBus over lerobot 0.6.1's FeetechMotorsBus.

Names verified at lerobot v0.6.1 (facts-lerobot.md section 3.4): FeetechMotorsBus(port, motors,
calibration=None, protocol_version=0); Motor(id, model, norm_mode); sync_read(data_name, motors,
*, normalize, num_retry) and sync_write(data_name, values, *, normalize, num_retry); connect(
handshake=True) pings every ID and asserts one firmware version per bus (feetech.py:145-157) and
writes no register (motors_bus.py:514-540). Raw values only (normalize=False).
"""

from __future__ import annotations

import fcntl
import termios
from collections.abc import Iterable, Mapping
from typing import Any

# SO-101 motor names and IDs (lerobot robots/so_follower/so_follower.py:50-62).
SO101_MOTORS: dict[str, int] = {
    "shoulder_pan": 1,
    "shoulder_lift": 2,
    "elbow_flex": 3,
    "wrist_flex": 4,
    "wrist_roll": 5,
    "gripper": 6,
}


class LeRobotMotorBus:
    """Adapter: Kedalion's MotorBus protocol on a connected FeetechMotorsBus-like object."""

    def __init__(self, bus: Any) -> None:
        self._bus = bus

    def sync_read(self, register: str, motors: Iterable[str]) -> dict[str, int]:
        values = self._bus.sync_read(register, list(motors), normalize=False)
        return {motor: int(value) for motor, value in values.items()}

    def sync_write(self, register: str, values: Mapping[str, int]) -> None:
        self._bus.sync_write(register, {m: int(v) for m, v in values.items()}, normalize=False)


def apply_serial_timeout(bus: Any, timeout_s: float) -> None:
    """Set the appendix Table 5 serial timeout on a connected FeetechMotorsBus.

    lerobot 0.6.1 replaces the SDK's PortHandler.setPacketTimeout with wire time + 50 ms
    (motors/feetech/feetech.py:76-86, installed per bus at :117-121), and every sync_read calls it
    after sending the request (scservo_sdk protocol_packet_handler.py syncReadTx), which overrides
    bus.set_timeout(). This installs, on this bus's port handler only, a setPacketTimeout that
    starts the same clock with the derived timeout instead. It also sets TIOCEXCL on the port
    (design 3.5: the supervisor process owns both follower ports), so any further open() of the
    tty, by a policy process or a second driver alike, fails with EBUSY until this process closes
    it (root processes are exempt; unverified on the rig's USB serial driver).
    """
    handler = bus.port_handler
    timeout_ms = timeout_s * 1000.0  # unit conversion; the SDK counts milliseconds

    def set_packet_timeout(packet_length: int) -> None:
        handler.packet_start_time = handler.getCurrentTime()
        handler.packet_timeout = timeout_ms

    handler.setPacketTimeout = set_packet_timeout
    fcntl.ioctl(handler.ser.fileno(), termios.TIOCEXCL)  # design 3.5: no second open of the port


def open_feetech_bus(port: str, motors: Mapping[str, int] = SO101_MOTORS, handshake: bool = True):
    """Open one bus without touching torque (no robot.connect(), no configure())."""
    from lerobot.motors import Motor, MotorNormMode
    from lerobot.motors.feetech import FeetechMotorsBus

    bus = FeetechMotorsBus(
        port=port,
        motors={
            name: Motor(motor_id, "sts3215", MotorNormMode.DEGREES)
            for name, motor_id in motors.items()
        },
    )
    bus.connect(handshake=handshake)
    return bus
