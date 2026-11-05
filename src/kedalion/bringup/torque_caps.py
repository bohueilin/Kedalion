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

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from kedalion.bringup.freeze import RULES, FreezeRefused, bound_record, freeze
from kedalion.bringup.measure import ceil_times
from kedalion.bringup.session_registers import SessionModes
from kedalion.safety.config import load_yaml
from kedalion.safety.registers import RegisterManifest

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


def _rules(root: Path) -> dict[str, Any]:
    return load_yaml(Path(root) / RULES)


def _check(path: Path) -> None:
    SessionModes.from_yaml(path)
    RegisterManifest.from_yaml(path, "follower")


def _freeze(root: Path, edits: dict, records: dict, frozen_by: str) -> dict[str, Any]:
    return freeze(
        root, REGISTERS, "config_version", edits, records, check=_check, frozen_by=frozen_by
    )


def freeze_velocity(root: Path, evidence_dir: Path, frozen_by: str) -> dict[str, Any]:
    """Table 2's per-mode Goal_Velocity, on the owner's step/s reading of the row-17 record."""
    record = bound_record(root, VELOCITY, evidence_dir)
    values = _rules(root)["goal_velocity"]
    edits = {("session_modes", mode, "Goal_Velocity"): int(v) for mode, v in values.items()}
    return _freeze(root, edits, {VELOCITY: record}, frozen_by)


def freeze_torque(
    root: Path, hold_evidence: Path, force_evidence: Path, frozen_by: str
) -> dict[str, Any]:
    """Torque_Limit per mode from the hold loads and the gripper tip-force readings."""
    records = {
        HOLD: bound_record(root, HOLD, hold_evidence),
        FORCE: bound_record(root, FORCE, force_evidence, accept=("PASS",)),
    }
    rules = _rules(root)["torque_limit"]
    loads = json.loads((Path(hold_evidence) / "hold_load.json").read_bytes())
    readings = json.loads((Path(force_evidence) / "tip_force.json").read_bytes())["readings"]
    cap, _ = gripper_cap(readings, rules)
    if cap is None:
        raise FreezeRefused(f"no gripper setting stayed within {rules['tip_force_max_n']} N")
    manifest = RegisterManifest.from_yaml(Path(root) / REGISTERS, "follower")
    max_torque = {m: int(v["Max_Torque_Limit"]) for m, v in manifest.expected.items()}
    if set(loads) != FOLLOWERS or any(
        not capture["load"] or any(set(sample) != set(max_torque) for sample in capture["load"])
        for capture in loads.values()
    ):
        raise FreezeRefused("hold loads require both followers and every motor in each sample")
    peak = peak_loads({arm: capture["load"] for arm, capture in loads.items()})
    values = session_torque(peak, max_torque, cap, rules)
    edits = {("session_modes", mode, "Torque_Limit"): v for mode, v in values.items()}
    return _freeze(root, edits, records, frozen_by)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="torque_caps")
    sub = parser.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("velocity")
    v.add_argument("--evidence-dir", required=True, type=Path)
    t = sub.add_parser("torque")
    t.add_argument("--hold-evidence", required=True, type=Path)
    t.add_argument("--force-evidence", required=True, type=Path)
    for p in (v, t):
        p.add_argument("--frozen-by", required=True)
        p.add_argument("--root", default=".", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "velocity":
            entry = freeze_velocity(args.root, args.evidence_dir, args.frozen_by)
        else:
            entry = freeze_torque(
                args.root, args.hold_evidence, args.force_evidence, args.frozen_by
            )
    except (OSError, ValueError, KeyError, FreezeRefused) as error:
        print(f"torque_caps: {error}")
        return 2
    print(json.dumps(entry["values"], sort_keys=True))
    print(f"froze {entry['config']} {entry['version'][0]} -> {entry['version'][1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
