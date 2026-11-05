"""Class C pinch / stall latch and the grasp-current freeze (appendix Table 8b class C, S10).

PinchLatch reads each tick's 1 Hz telemetry (configs/data/sidecar.yaml polls Present_Current on
all follower motors, Table 2 addr 69 and Table 8a S8) and latches a gripper whose current
exceeds current_raw while its goal lies more than error_units (5 % of the 0-100 range) beyond
the present position in the closing direction, on polls at least hold_s (300 ms) apart (Table
8a S10); at 1 Hz that is the second such poll in a row. A latched gripper gets the target
present - closing_sign x open_units (Table 8b class C: open 20 % of range) and the arm HOLDs
(Supervisor.pinch_check); the latch does not clear in the session. The appendix's alternative,
torque off the gripper only (S10, D-07 pinch-release), is not used: HOLD re-sends the whole
last applied target every tick and any Goal_Position write switches torque back on (Table 2
addr 40); D-07's servo-side pinch-release stays (gripper Protective_Torque 0 in the manifest).
current_raw follows Table 2 addr 28's gripper rule, ceil(1.3 x p95 measured grasp current / 6.5
mA) bounded [140, 415]; the same p95 capture gives the gripper Protection_Current (addr 28) and
Overload_Torque, ceil(1.3 x p95 measured grasp duty) in % (addr 36). freeze_grasp writes them
into configs/safety/pinch.yaml and the follower manifest from the sealed S10-01-grasp-current.

`uv run python -m kedalion.bringup.pinch --evidence-dir E --frozen-by NAME`
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, PositiveFloat, PositiveInt

from kedalion.bringup.measure import ceil_times
from kedalion.safety.config import TBD, FrozenModel, load_yaml
from kedalion.stats import percentile_nearest_rank

PINCH = "configs/safety/pinch.yaml"
REGISTERS = "configs/safety/registers.yaml"
CRITERION = "S10-01-grasp-current"
NS_PER_S = 1_000_000_000  # unit conversion
GRIPPER_RANGE = (0.0, 100.0)  # LeRobot RANGE_0_100 over the calibrated gripper range
DUTY_PER_PERCENT = 10  # Present_Load counts 0.1 % duty (Table 2 addr 60); Overload_Torque is in %
SIDES = ("left", "right")  # BiSOFollower key prefixes


class PinchConfig(FrozenModel):
    schema_version: Literal[1]
    current_raw: PositiveInt | Literal["TBD-measure"]
    closing_sign: Literal[1, -1, "TBD-measure"]
    error_units: PositiveFloat
    hold_s: PositiveFloat
    open_units: PositiveFloat
    config_version: str = Field(min_length=1)

    @classmethod
    def from_yaml(cls, path: Path) -> PinchConfig:
        return cls.model_validate(load_yaml(path))

    def measured(self) -> tuple[int, int]:
        """(current_raw, closing_sign); ValueError while either is TBD-measure."""
        if TBD in (self.current_raw, self.closing_sign):
            raise ValueError(f"{PINCH}: current_raw / closing_sign are TBD-measure (Task 7.42)")
        return int(self.current_raw), int(self.closing_sign)


class PinchLatch:
    def __init__(self, cfg: PinchConfig) -> None:
        self.cfg = cfg
        self.current_raw, self.sign = cfg.measured()
        self.latched: set[str] = set()
        self._since: dict[str, int] = {}

    def observe(
        self,
        t_ns: int,
        telemetry: Mapping[str, Any] | None,
        goal: Mapping[str, float],
        present: Mapping[str, float],
    ) -> dict[str, float]:
        """Grippers that latch now -> their opening target (module docstring)."""
        currents = (telemetry or {}).get("Present_Current")
        if not isinstance(currents, Mapping):
            return {}  # no poll this tick, or a failed read (READ_FAIL is handled elsewhere)
        opened = {}
        for side in SIDES:
            key, raw = f"{side}_gripper.pos", currents.get(f"{side}/gripper")
            if raw is None or key in self.latched or key not in goal or key not in present:
                continue
            closing = (goal[key] - present[key]) * self.sign > self.cfg.error_units
            if (int(raw) & 0x7FFF) > self.current_raw and closing:  # bits 0-14, see grasp_values
                since = self._since.setdefault(key, t_ns)
                if t_ns - since >= self.cfg.hold_s * NS_PER_S:
                    self.latched.add(key)
                    target = present[key] - self.sign * self.cfg.open_units
                    opened[key] = min(max(target, GRIPPER_RANGE[0]), GRIPPER_RANGE[1])
            else:
                self._since.pop(key, None)
        return opened


def grasp_values(samples: Sequence[Mapping[str, Mapping[str, int]]], rules: Mapping) -> dict:
    """Table 2 addr 28 and 36 gripper rules over the grasp samples (grip_capture's)."""
    # Present_Current magnitude only (bits 0-14): lerobot decodes no sign bit for it
    # (feetech/tables.py:207-216), and Feetech's SMS_STS ReadCurrent reads bit 15 as the
    # direction (experience, unverified for the STS3215), which abs() would keep.
    currents = [int(s["Present_Current"]["gripper"]) & 0x7FFF for s in samples]
    duties = [abs(int(s["Present_Load"]["gripper"])) / DUTY_PER_PERCENT for s in samples]
    p95_current = percentile_nearest_rank(currents, rules["percentile"])
    p95_duty = percentile_nearest_rank(duties, rules["percentile"])
    low, high = rules["current_bounds"]
    overload = ceil_times(rules["margin"], p95_duty)
    if overload > 100:  # Overload_Torque is a percentage of the maximum torque
        raise ValueError(f"Overload_Torque {overload} % from a p95 grasp duty of {p95_duty} %")
    return {
        "p95_current_raw": p95_current,
        "p95_duty_percent": p95_duty,
        "current_raw": min(max(ceil_times(rules["margin"], p95_current), low), high),
        "overload_torque": overload,
    }
