"""Register writes after connect() and on every mode change (design D-09, appendix Table 2).

lerobot 0.6.1's configure() runs at every follower connect(): with torque off and Lock 0 it
writes Return_Delay_Time 0, Maximum_Acceleration 254, Acceleration 254, Operating_Mode 0, the PID
gains 16/0/32, clears Phase bit 4 and, on the gripper, Max_Torque_Limit 500, Protection_Current
250 and Overload_Torque 25 (robots/so_follower/so_follower.py:159-171,
motors/feetech/feetech.py:209-225, motors/motors_bus.py:676-691), so the EEPROM values persist.
after_connect() re-writes every manifest register that configure() touches and that no longer
holds its Table 2 lab value, writes the mode's session registers (Acceleration, Goal_Velocity,
Torque_Limit; D-09, Table 2 addr 41/46/48), then reads every manifest register back before any
motion (Table 8a S7, Table 8d guard 7). change_mode() writes and reads back the session
registers on every mode change. A TBD-measure value refuses before anything is written.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from kedalion.bringup.commissioning import by_register
from kedalion.hardware.bus import MotorBus
from kedalion.hardware.guarded_bus import GuardedBus
from kedalion.safety.config import TBD, load_yaml
from kedalion.safety.limiter import MODES
from kedalion.safety.registers import (
    Expected,
    Mismatch,
    RegisterManifest,
    WritePolicy,
    diff_readback,
    read_registers,
)

# lerobot 0.6.1 configure() and configure_motors() targets (sources in the module docstring).
LEROBOT_CONNECT_WRITES = frozenset(
    {
        "Return_Delay_Time",
        "Maximum_Acceleration",
        "Acceleration",
        "Phase",
        "Operating_Mode",
        "P_Coefficient",
        "I_Coefficient",
        "D_Coefficient",
        "Max_Torque_Limit",
        "Protection_Current",
        "Overload_Torque",
    }
)
SESSION_REGISTERS = ("Acceleration", "Goal_Velocity", "Torque_Limit")  # SRAM, Table 2
FLOORS = {"Acceleration": 10, "Goal_Velocity": 1}  # Table 2: addr 41 never below 10, 46 never 0


@dataclass(frozen=True)
class SessionModes:
    """session_modes of configs/safety/registers.yaml: mode -> register -> value or per motor."""

    modes: Mapping[str, Mapping[str, Expected | Mapping[str, Expected]]]

    @classmethod
    def from_yaml(cls, path: Path) -> SessionModes:
        modes = load_yaml(path)["session_modes"]
        if set(modes) != set(MODES):
            raise ValueError(f"session_modes must name exactly {MODES}")
        for mode, registers in modes.items():
            if set(registers) != set(SESSION_REGISTERS):
                raise ValueError(f"session_modes.{mode} must set exactly {SESSION_REGISTERS}")
            for register, floor in FLOORS.items():
                spec = registers[register]
                values = spec.values() if isinstance(spec, Mapping) else [spec]
                low = [v for v in values if v != TBD and int(v) < floor]
                if low:
                    raise ValueError(f"session_modes.{mode}.{register} below {floor}: {low}")
        return cls(modes)

    def values(self, mode: str, motors: Sequence[str]) -> dict[str, dict[str, Expected]]:
        """register -> motor -> value; refuses (ValueError) while any value is TBD-measure."""
        out: dict[str, dict[str, Expected]] = {}
        for register in SESSION_REGISTERS:
            spec = self.modes[mode][register]
            out[register] = {m: spec[m] if isinstance(spec, Mapping) else spec for m in motors}
        unmeasured = sorted(
            f"{mode}.{register}.{motor}"
            for register, values in out.items()
            for motor, value in values.items()
            if value == TBD
        )
        if unmeasured:
            raise ValueError(f"session register values still TBD-measure: {unmeasured}")
        return out


@dataclass(frozen=True)
class SessionCheck:
    rewritten: dict[str, dict[str, int]]  # register -> motor -> lab value put back
    readback: dict[str, dict[str, int]]
    mismatches: list[Mismatch]


def with_mode(manifest: RegisterManifest, modes: SessionModes, mode: str) -> RegisterManifest:
    """The manifest with the mode's session registers (Table 2 addr 41/46/48) per motor."""
    motors = sorted(manifest.expected)
    values = modes.values(mode, motors)
    expected = {
        motor: {**registers, **{r: values[r][motor] for r in SESSION_REGISTERS}}
        for motor, registers in manifest.expected.items()
    }
    return RegisterManifest(role=manifest.role, expected=expected)


def change_mode(bus: MotorBus, modes: SessionModes, mode: str, motors: Sequence[str]):
    """Write the mode's SRAM session registers, read them back; returns the mismatches."""
    values = modes.values(mode, sorted(motors))
    for register in SESSION_REGISTERS:
        bus.sync_write(register, {m: int(v) for m, v in values[register].items()})
    expected = {m: {r: values[r][m] for r in SESSION_REGISTERS} for m in sorted(motors)}
    readback = {r: bus.sync_read(r, sorted(motors)) for r in SESSION_REGISTERS}
    return diff_readback(RegisterManifest(role="session", expected=expected), readback)


def after_connect(
    bus: MotorBus,
    manifest: RegisterManifest,
    policy: WritePolicy,
    modes: SessionModes,
    mode: str,
) -> SessionCheck:
    """Put back what configure() overwrote, write the mode, read every register back."""
    target = with_mode(manifest, modes, mode)
    by_register(target)  # refuses any TBD-measure value before the first bus access
    motors = sorted(target.expected)
    before = read_registers(bus, target)
    rewritten: dict[str, dict[str, int]] = {}
    for register in sorted(LEROBOT_CONNECT_WRITES & policy.eeprom_registers):
        for motor in motors:
            want = target.expected[motor].get(register)
            if want is not None and before.get(register, {}).get(motor) != want:
                rewritten.setdefault(register, {})[motor] = int(want)
    if rewritten:
        guarded = GuardedBus(bus, policy)
        present = bus.sync_read("Present_Position", motors)
        guarded.sync_write("Torque_Enable", dict.fromkeys(motors, 0))
        guarded.sync_write("Lock", dict.fromkeys(motors, 0))
        with guarded.commissioning(motors):
            for register, values in rewritten.items():
                guarded.sync_write(register, values)
        guarded.sync_write("Goal_Position", present)  # torque returns where the arm rests
        guarded.sync_write("Torque_Enable", dict.fromkeys(motors, 1))
        guarded.sync_write("Lock", dict.fromkeys(motors, 1))
    change_mode(bus, modes, mode, motors)
    readback = read_registers(bus, target)
    return SessionCheck(rewritten, readback, diff_readback(target, readback))
