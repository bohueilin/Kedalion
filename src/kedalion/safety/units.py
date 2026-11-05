"""Raw STS3215 steps <-> LeRobot units, mirroring LeRobot 0.6.1 normalization.

LeRobot v0.6.1 src/lerobot/motors/motors_bus.py:854-911: DEGREES = (raw - mid) * 360 / 4095 with
mid = (range_min + range_max) / 2, not clamped; the gripper uses RANGE_0_100 over the
calibrated range, clamped. Table 1.11: 12-bit encoder, "0.088 deg (360 deg / 4095)".
Encoding refuses anything a servo cannot be commanded to, instead of clipping it.
"""

from collections.abc import Mapping
from dataclasses import dataclass

RESOLUTION = 4095  # LeRobot's DEGREES divisor and the top raw step (Table 1.11)


@dataclass(frozen=True)
class JointCalibration:
    range_min: int
    range_max: int
    degrees: bool  # False: RANGE_0_100 (the gripper)

    def __post_init__(self) -> None:
        if not 0 <= self.range_min < self.range_max <= RESOLUTION:
            raise ValueError(f"need 0 <= range_min < range_max <= {RESOLUTION}")


class RawCodec:
    def __init__(self, joints: Mapping[str, JointCalibration]) -> None:
        self.joints = dict(joints)

    @classmethod
    def from_lerobot_calibration(
        cls, data: Mapping[str, Mapping[str, int]], gripper: str = "gripper"
    ) -> "RawCodec":
        joints = {}
        for motor, entry in data.items():
            if entry.get("drive_mode", 0) != 0:
                raise ValueError(f"{motor}: drive_mode {entry['drive_mode']} is not supported")
            joints[motor] = JointCalibration(
                int(entry["range_min"]),
                int(entry["range_max"]),
                degrees=motor != gripper,
            )
        return cls(joints)

    def decode(self, raw: Mapping[str, int]) -> dict[str, float]:
        out: dict[str, float] = {}
        for motor, value in raw.items():
            j = self.joints[motor]
            if j.degrees:
                out[motor] = (value - (j.range_min + j.range_max) / 2) * 360 / RESOLUTION
            else:
                bounded = min(max(value, j.range_min), j.range_max)
                out[motor] = (bounded - j.range_min) / (j.range_max - j.range_min) * 100
        return out

    def encode(self, units: Mapping[str, float]) -> dict[str, int]:
        out: dict[str, int] = {}
        for motor, value in units.items():
            j = self.joints[motor]
            if j.degrees:
                raw = round(value * RESOLUTION / 360 + (j.range_min + j.range_max) / 2)
            else:
                if not 0.0 <= value <= 100.0:
                    raise ValueError(f"{motor}: {value} is outside 0-100")
                raw = round(j.range_min + value / 100 * (j.range_max - j.range_min))
            if not 0 <= raw <= RESOLUTION:
                raise ValueError(f"{motor}: {value} maps to raw {raw}, outside 0-{RESOLUTION}")
            out[motor] = raw
        return out
