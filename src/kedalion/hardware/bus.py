"""MotorBus protocol and an in-memory FakeBus for hardware-free tests.

Values are raw register integers under LeRobot v0.6.1 register names
(src/lerobot/motors/feetech/tables.py:41-101). The G7 adapter maps this onto
FeetechMotorsBus.sync_read/sync_write with normalize=False. A failed read raises
ConnectionError, as FeetechMotorsBus does (src/lerobot/motors/motors_bus.py:1173-1197);
a sync write gets no status packet, so a write to an absent motor is silently lost, as
on the real bus (Table 5: "a lost packet goes unnoticed").
"""

from collections.abc import Mapping, Sequence
from typing import Protocol


class MotorBus(Protocol):
    def sync_read(self, register: str, motors: Sequence[str]) -> dict[str, int]: ...

    def sync_write(self, register: str, values: dict[str, int]) -> None: ...


class FakeBus:
    """Registers in a dict; with track_goal, Present_Position follows Goal_Position at once."""

    def __init__(
        self, registers: Mapping[str, Mapping[str, int]], *, track_goal: bool = False
    ) -> None:
        self.registers = {name: dict(values) for name, values in registers.items()}
        self.track_goal = track_goal
        self.absent: set[str] = set()
        self.calls: list[tuple[str, str, dict[str, int]]] = []

    def sync_read(self, register: str, motors: Sequence[str]) -> dict[str, int]:
        missing = sorted(set(motors) & self.absent)
        if missing:
            raise ConnectionError(f"no status packet from {', '.join(missing)} reading {register}")
        values = {motor: self.registers[register][motor] for motor in motors}
        self.calls.append(("read", register, dict(values)))
        return values

    def sync_write(self, register: str, values: dict[str, int]) -> None:
        self.calls.append(("write", register, dict(values)))
        delivered = {m: v for m, v in values.items() if m not in self.absent}
        self.registers.setdefault(register, {}).update(delivered)
        if self.track_goal and register == "Goal_Position":
            self.registers.setdefault("Present_Position", {}).update(delivered)

    def writes(self, register: str) -> list[dict[str, int]]:
        return [values for kind, name, values in self.calls if kind == "write" and name == register]
