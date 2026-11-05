"""Register manifest (appendix Table 2) and the read-back diff behind the READY guard.

Mismatch kinds: "changed" (value differs), "missing" (expected, not read back),
"unmeasured" (the manifest still says TBD-measure), "unexpected" (a motor the manifest
does not name). Any mismatch refuses READY (Table 2 rule; Table 8d guard 7).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from kedalion.evidence.canonical import canonical_digest
from kedalion.safety.config import TBD, FrozenModel, load_yaml

if TYPE_CHECKING:
    from kedalion.hardware.bus import MotorBus

Expected = int | Literal["TBD-measure"]


class _RoleSpec(FrozenModel):
    all_motors: dict[str, Expected]
    per_motor: dict[str, dict[str, Expected]]


@dataclass(frozen=True)
class WritePolicy:
    torque_enable_allowed: frozenset[int]
    eeprom_registers: frozenset[str]


def load_write_policy(path: Path) -> WritePolicy:
    policy = load_yaml(path)["write_policy"]
    return WritePolicy(
        torque_enable_allowed=frozenset(int(v) for v in policy["torque_enable_allowed"]),
        eeprom_registers=frozenset(str(r) for r in policy["eeprom_registers"]),
    )


@dataclass(frozen=True)
class Mismatch:
    motor: str
    register: str
    expected: int | str | None
    observed: int | None
    kind: Literal["changed", "missing", "unmeasured", "unexpected"]


@dataclass(frozen=True)
class RegisterManifest:
    role: str
    expected: Mapping[str, Mapping[str, Expected]]  # motor -> register -> value

    @classmethod
    def from_yaml(cls, path: Path, role: str) -> "RegisterManifest":
        data = load_yaml(path)
        spec = _RoleSpec.model_validate(data["roles"][role])
        motors = [str(m) for m in data["motors"]]
        unknown = sorted(set(spec.per_motor) - set(motors))
        if unknown:
            raise ValueError(f"per_motor names unknown motors: {unknown}")
        expected = {m: {**spec.all_motors, **spec.per_motor.get(m, {})} for m in motors}
        return cls(role=role, expected=expected)

    def with_calibration(self, calibration: Mapping[str, Mapping[str, int]]) -> "RegisterManifest":
        """Add Min/Max_Position_Limit and Homing_Offset (Table 2 addr 9/11/31) from a
        LeRobot calibration JSON: {motor: {id, drive_mode, homing_offset, range_min, range_max}}.
        """
        if set(calibration) != set(self.expected):
            raise ValueError("calibration motors differ from the manifest motors")
        expected = {
            motor: {
                **values,
                "Min_Position_Limit": int(calibration[motor]["range_min"]),
                "Max_Position_Limit": int(calibration[motor]["range_max"]),
                "Homing_Offset": int(calibration[motor]["homing_offset"]),
            }
            for motor, values in self.expected.items()
        }
        return RegisterManifest(role=self.role, expected=expected)

    def registers(self) -> list[str]:
        return sorted({register for values in self.expected.values() for register in values})

    def digest(self) -> str:
        plain = {m: dict(v) for m, v in self.expected.items()}
        return canonical_digest({"role": self.role, "expected": plain})


def read_registers(bus: "MotorBus", manifest: RegisterManifest) -> dict[str, dict[str, int]]:
    """One sync_read per register over the motors that carry it."""
    readback: dict[str, dict[str, int]] = {}
    for register in manifest.registers():
        motors = sorted(m for m, values in manifest.expected.items() if register in values)
        readback[register] = bus.sync_read(register, motors)
    return readback


def diff_readback(
    manifest: RegisterManifest, readback: Mapping[str, Mapping[str, int]]
) -> list[Mismatch]:
    mismatches: list[Mismatch] = []
    for motor in sorted(manifest.expected):
        for register, want in sorted(manifest.expected[motor].items()):
            got = readback.get(register, {}).get(motor)
            if want == TBD:
                mismatches.append(Mismatch(motor, register, want, got, "unmeasured"))
            elif got is None:
                mismatches.append(Mismatch(motor, register, want, None, "missing"))
            elif got != want:
                mismatches.append(Mismatch(motor, register, want, got, "changed"))
    for register, values in sorted(readback.items()):
        for motor in sorted(set(values) - set(manifest.expected)):
            mismatches.append(Mismatch(motor, register, None, values[motor], "unexpected"))
    return mismatches
