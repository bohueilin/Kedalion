"""Register manifest (appendix Table 2) and the read-back diff behind the READY guard.

Mismatch kinds: "changed" (value differs), "missing" (expected, not read back),
"unmeasured" (the manifest still says TBD-measure), "unexpected" (a motor the manifest
does not name). Any mismatch refuses READY (Table 2 rule; Table 8d guard 7).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from kedalion.evidence.canonical import canonical_digest
from kedalion.safety.config import FrozenModel, load_yaml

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
