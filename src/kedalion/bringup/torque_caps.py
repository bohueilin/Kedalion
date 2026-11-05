"""Per-mode Torque_Limit and Goal_Velocity, frozen into session_modes (appendix Table 2).

Torque_Limit (addr 48, 0.1 % units). The hold requirement of an arm joint is ceil(hold_margin x
the largest |Present_Load| sampled while the arm holds the worst pose: fully extended with the
heaviest task object, both arms pooled) and never below the gravity floor that Table 2 states
for shoulder_lift and elbow_flex. A mode's value is its Table 2 session cap (TELEOP 800,
AUTONOMOUS 600; PARK 500 per Table 8a S8; RECOVERY 500 per Table 8c), capped by the joint's
Max_Torque_Limit (addr 16) and raised to the hold requirement (Table 8b HOLD keeps the session
value, never below the gravity requirement); RECOVERY also to recovery_factor x the measured
hold (addr 48). A requirement above Max_Torque_Limit refuses. The gripper gets, in every mode,
the largest Table 2 gripper setting whose tip force stayed within tip_force_max_n at every Table
8a S7 distance on both grippers (S7; Table 8e row 10); none passing refuses.
Goal_Velocity (addr 46): Table 2's per-mode values, frozen on the owner's reading of the
RECORDED week0-17-velocity-unit record as step/s (Task 7.15 Step 21).

`uv run python -m kedalion.bringup.torque_caps velocity --evidence-dir W0 --frozen-by OWNER`
`uv run python -m kedalion.bringup.torque_caps torque --hold-evidence H --force-evidence F
 --frozen-by NAME`
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from kedalion.bringup.freeze import FreezeRefused
from kedalion.bringup.measure import ceil_times

REGISTERS = "configs/safety/registers.yaml"
VELOCITY = "week0-17-velocity-unit"
HOLD = "block1-10-hold-load"
FORCE = "8e-row10-01-gripper-pinch"
FOLLOWERS = frozenset({"follower_left", "follower_right"})  # the two Table 8a S7 grippers


def peak_loads(loads: Mapping[str, Sequence[Mapping[str, int]]]) -> dict[str, int]:
    """arm -> samples (motor -> raw Present_Load) to the largest |load| per motor."""
    peak: dict[str, int] = {}
    for samples in loads.values():
        for sample in samples:
            for motor, raw in sample.items():
                peak[motor] = max(peak.get(motor, 0), abs(int(raw)))
    return peak


def session_torque(
    peak: Mapping[str, int], max_torque: Mapping[str, int], gripper: int, rules: Mapping
) -> dict[str, dict[str, int]]:
    """mode -> motor -> Torque_Limit (module docstring)."""
    floor = rules["gravity_floor"]
    out: dict[str, dict[str, int]] = {}
    for mode, cap in rules["mode_caps"].items():
        values = {"gripper": int(gripper)}
        for motor, load in peak.items():
            if motor == "gripper":
                continue
            need = max(ceil_times(rules["hold_margin"], load), int(floor.get(motor, 0)))
            if mode == "RECOVERY":
                need = max(need, ceil_times(rules["recovery_factor"], load))
            if need > max_torque[motor]:
                raise FreezeRefused(
                    f"{motor}: hold requirement {need} > Max_Torque_Limit {max_torque[motor]}"
                )
            values[motor] = max(min(int(cap), max_torque[motor]), need)
        out[mode] = dict(sorted(values.items()))
    return out


def gripper_cap(readings: Sequence[Mapping[str, Any]], rules: Mapping) -> tuple[int | None, float]:
    """(largest passing setting, its largest force) or (None, the smallest largest force).
    A setting passes when every arm read every S7 distance and no force exceeds the limit."""
    arms = FOLLOWERS
    distances = {float(d) for d in rules["scale_distances_mm"]}
    worst: dict[int, float] = {}
    seen: dict[int, set] = {}
    for r in readings:
        setting = int(r["setting"])
        worst[setting] = max(worst.get(setting, 0.0), float(r["force_n"]))
        seen.setdefault(setting, set()).add((r["arm"], float(r["distance_mm"])))
    complete = {s for s in worst if seen[s] == {(a, d) for a in arms for d in distances}}
    passing = [
        s
        for s in complete
        if s in rules["gripper_settings"] and worst[s] <= float(rules["tip_force_max_n"])
    ]
    if passing:
        return max(passing), worst[max(passing)]
    return None, min(worst.values(), default=float("inf"))
