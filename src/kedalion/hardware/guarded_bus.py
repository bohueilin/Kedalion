"""A MotorBus wrapper that enforces the Table 2 write rules on supervisor-owned buses.

- Torque_Enable writes are limited to the whitelist (Table 2 addr 40: {0, 1, 2}; the
  value 128 re-centres the position and belongs only to the calibration tool).
- EEPROM registers are writable only for the motors named by commissioning().
  Torque_Enable == 0 and Lock == 0 are checked at entry and before every EEPROM write
  ("every EEPROM write happens once, with torque off and Lock = 0"; "never write EEPROM
  from a fault handler").
"""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager

from kedalion.hardware.bus import MotorBus
from kedalion.safety.registers import WritePolicy


class WriteRefused(PermissionError):
    """The write breaks a Table 2 rule; nothing reached the bus."""


class GuardedBus:
    def __init__(self, inner: MotorBus, policy: WritePolicy) -> None:
        self._inner = inner
        self._policy = policy
        self._eeprom_motors: frozenset[str] | None = None

    def sync_read(self, register: str, motors: Sequence[str]) -> dict[str, int]:
        return self._inner.sync_read(register, motors)

    def sync_write(self, register: str, values: dict[str, int]) -> None:
        if register == "Torque_Enable":
            bad = sorted(
                {v for v in values.values() if v not in self._policy.torque_enable_allowed}
            )
            if bad:
                allowed = sorted(self._policy.torque_enable_allowed)
                raise WriteRefused(
                    f"Torque_Enable values {bad} are outside the whitelist {allowed}"
                )
        if register in self._policy.eeprom_registers:
            if self._eeprom_motors is None:
                raise WriteRefused(
                    f"{register} is an EEPROM register; write it only inside commissioning()"
                )
            if not set(values) <= self._eeprom_motors:
                raise WriteRefused("EEPROM write targets are outside commissioning motor set")
            self._check_eeprom_conditions(sorted(values))
        self._inner.sync_write(register, values)

    def _check_eeprom_conditions(self, motors: Sequence[str]) -> None:
        torque = self._inner.sync_read("Torque_Enable", motors)
        lock = self._inner.sync_read("Lock", motors)
        not_ready = sorted(m for m in motors if torque[m] != 0 or lock[m] != 0)
        if not_ready:
            raise WriteRefused(
                f"EEPROM writes need Torque_Enable 0 and Lock 0; not on {', '.join(not_ready)}"
            )

    @contextmanager
    def commissioning(self, motors: Sequence[str]) -> Iterator[None]:
        self._check_eeprom_conditions(motors)
        self._eeprom_motors = frozenset(motors)
        try:
            yield
        finally:
            self._eeprom_motors = None
