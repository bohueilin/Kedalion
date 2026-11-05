"""Register commissioning against G5's manifest over the MotorBus protocol (appendix Table 2).

Rule (Table 2 preamble): every EEPROM write happens once, with torque off and Lock = 0, followed
by a power cycle and a read-back that is hashed into the evidence bundle; at every READY entry
the manifest is verified read-only. The manifest is G5's RegisterManifest (motor -> register ->
raw value) and the writes go through G5's GuardedBus, whose commissioning() window re-reads
Torque_Enable 0 and Lock 0 before any EEPROM register may be written.
"""

from __future__ import annotations

from collections.abc import Callable

from kedalion.hardware.bus import MotorBus
from kedalion.hardware.guarded_bus import GuardedBus
from kedalion.safety.config import TBD
from kedalion.safety.registers import (
    RegisterManifest,
    WritePolicy,
    diff_readback,
    read_registers,
)

# Never written by commissioning: setup-only registers (Table 2 rows 5/6), the torque and lock
# switches (written only by the fixed sequence below) and the per-tick goal register.
NOT_IN_MANIFEST = frozenset({"ID", "Baud_Rate", "Torque_Enable", "Lock", "Goal_Position"})


def by_register(manifest: RegisterManifest) -> dict[str, dict[str, int]]:
    """G5's motor -> register -> value regrouped as register -> motor -> value for sync_write."""
    unmeasured = sorted(
        f"{motor}.{register}"
        for motor, values in manifest.expected.items()
        for register, value in values.items()
        if value == TBD
    )
    if unmeasured:
        raise ValueError(f"manifest values still TBD-measure: {unmeasured}")
    grouped: dict[str, dict[str, int]] = {}
    for motor, values in sorted(manifest.expected.items()):
        for register, value in values.items():
            grouped.setdefault(register, {})[motor] = int(value)
    return dict(sorted(grouped.items()))


def write_registers(bus: MotorBus, manifest: RegisterManifest, policy: WritePolicy) -> list[str]:
    """Torque off, Lock 0, then each manifest register inside GuardedBus.commissioning()."""
    grouped = by_register(manifest)
    forbidden = sorted(NOT_IN_MANIFEST & set(grouped))
    if forbidden:
        raise ValueError(f"registers not allowed in a commissioning manifest: {forbidden}")
    motors = sorted(manifest.expected)
    guarded = GuardedBus(bus, policy)
    guarded.sync_write("Torque_Enable", dict.fromkeys(motors, 0))
    guarded.sync_write("Lock", dict.fromkeys(motors, 0))
    order = ["Torque_Enable", "Lock"]
    with guarded.commissioning(motors):
        for register, values in grouped.items():
            guarded.sync_write(register, values)
            order.append(register)
    return order


def read_back(bus: MotorBus, manifest: RegisterManifest) -> dict[str, dict[str, int]]:
    """Read-only: register -> motor -> raw value for every manifest entry (G5 read_registers)."""
    return read_registers(bus, manifest)


def verify(bus: MotorBus, manifest: RegisterManifest, diff: Callable = diff_readback):
    """Read back the manifest's registers and diff them (G5 diff_readback)."""
    readback = read_back(bus, manifest)
    return readback, diff(manifest, readback)
