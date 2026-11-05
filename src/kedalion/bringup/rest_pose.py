"""Rest pose and PARK thresholds, measured at the rest fixture and frozen into limits.yaml.

The capture (kedalion.lerobot_adapters.rest_hw, kedalion.bringup.measure.rest_capture) reads
each follower resting on its padded rest fixture with torque off, then held where it rests with
torque on for still_min_ticks periods. Derived in LeRobot units with each unit's calibration
(G5's RawCodec):
- park.rest_pose.<arm>.<motor>: the median of the torque-off readings (Table 8b: the documented
  rest pose, per unit);
- park.rest_tolerance_gripper: Table 8b's 3 deg (park.rest_tolerance_arm_deg) as gripper units,
  3 x 4095 / 360 steps over the calibrated gripper span x 100 (Table 1.11), the smaller arm;
- park.still_max_step_arm_deg / _gripper: still_factor x the p99.9 (nearest rank) of the
  per-period position steps while held, both arms pooled (Table 8a S6 calibrates limits at 1.5 x
  p99.9; Table 5: p99.9 needs >= 10,000 ticks), never below one encoder step.
The freeze refuses unless the record binds the evidence, every unit's committed calibration file
still has the SHA-256 it had at the capture (a recalibration moves LeRobot degrees), and every
held sample lies within the rest tolerance of the rest pose (else AT_REST could never fire).

`uv run python -m kedalion.bringup.rest_pose --evidence-dir E --frozen-by NAME`
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections.abc import Mapping, Sequence
from itertools import pairwise
from pathlib import Path
from typing import Any

from kedalion.bringup.calibration import arm_ids
from kedalion.bringup.freeze import RULES, FreezeRefused, bound_record, freeze
from kedalion.bringup.rig import RigConfig
from kedalion.evidence.canonical import sha256_hex
from kedalion.safety.config import load_yaml
from kedalion.safety.limiter import LimitsConfig, is_gripper
from kedalion.safety.units import RESOLUTION, RawCodec
from kedalion.stats import percentile_nearest_rank

LIMITS = "configs/safety/limits.yaml"
CRITERION = "block1-11-rest-pose"
P999 = 0.999  # Table 6 and Table 8a S6: the 99.9th percentile


def rest_values(
    captures: Mapping[str, Mapping[str, Any]], tolerance_arm_deg: float, rules: Mapping
) -> dict[str, Any]:
    """arm -> {"calibration": LeRobot JSON, "off": [...], "on": [...]} to the park values."""
    rest, steps, tolerances, floors = {}, {"arm": [], "gripper": []}, [], []
    for arm, capture in sorted(captures.items()):
        calibration = capture["calibration"]
        codec = RawCodec.from_lerobot_calibration(calibration)
        off = [codec.decode(sample) for sample in capture["off"]]
        on = [codec.decode(sample) for sample in capture["on"]]
        if len(on) < int(rules["still_min_ticks"]):
            raise ValueError(f"{arm}: {len(on)} held samples < {rules['still_min_ticks']}")
        rest[arm] = {m: statistics.median(sample[m] for sample in off) for m in off[0]}
        for before, after in pairwise(on):
            for m in after:
                steps["gripper" if is_gripper(m) else "arm"].append(abs(after[m] - before[m]))
        span = calibration["gripper"]["range_max"] - calibration["gripper"]["range_min"]
        tolerances.append(tolerance_arm_deg * RESOLUTION / 360 / span * 100)
        floors.append(100 / span)
    values = {
        "rest_pose": rest,
        "rest_tolerance_gripper": min(tolerances),
        "still_max_step_arm_deg": max(
            rules["still_factor"] * percentile_nearest_rank(steps["arm"], P999), 360 / RESOLUTION
        ),
        "still_max_step_gripper": max(
            rules["still_factor"] * percentile_nearest_rank(steps["gripper"], P999), max(floors)
        ),
    }
    for arm, capture in captures.items():
        codec = RawCodec.from_lerobot_calibration(capture["calibration"])
        for sample in map(codec.decode, capture["on"]):
            for m, q in sample.items():
                limit = values["rest_tolerance_gripper"] if is_gripper(m) else tolerance_arm_deg
                if abs(q - rest[arm][m]) > limit:
                    raise ValueError(f"{arm}/{m} held {q:.3f}, rest {rest[arm][m]:.3f}: drifts")
    return values


def committed_calibration(root: Path, arm: str) -> bytes:
    rig = RigConfig.from_yaml(Path(root) / "configs/robots/rig.yaml", allow_tbd=True)  # no camera
    _, arm_id = arm_ids(rig)[arm]
    return (Path(root) / "calibration" / f"{arm_id}.json").read_bytes()


def freeze_rest(root: Path, evidence_dir: Path, frozen_by: str) -> dict[str, Any]:
    """Re-derive the park values from the sealed capture and freeze them into limits.yaml."""
    root = Path(root)
    record = bound_record(root, CRITERION, evidence_dir)
    captures = json.loads((Path(evidence_dir) / "rest.json").read_bytes())
    for arm, capture in captures.items():
        if sha256_hex(committed_calibration(root, arm)) != capture["calibration_sha256"]:
            raise FreezeRefused(f"{arm}: calibration changed since the capture; measure again")
    limits = LimitsConfig.from_yaml(root / LIMITS)
    try:
        values = rest_values(
            captures, limits.park.rest_tolerance_arm_deg, load_yaml(root / RULES)["rest"]
        )
    except ValueError as error:
        raise FreezeRefused(str(error)) from error
    edits: dict[tuple[str, ...], Any] = {
        ("park", "rest_pose", arm, motor): q
        for arm, pose in values.pop("rest_pose").items()
        for motor, q in pose.items()
    }
    edits |= {("park", key): value for key, value in values.items()}
    return freeze(
        root,
        LIMITS,
        "config_version",
        edits,
        {CRITERION: record},
        check=LimitsConfig.from_yaml,
        frozen_by=frozen_by,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rest_pose")
    parser.add_argument("--evidence-dir", required=True, type=Path)
    parser.add_argument("--frozen-by", required=True)
    parser.add_argument("--root", default=".", type=Path)
    args = parser.parse_args(argv)
    try:
        entry = freeze_rest(args.root, args.evidence_dir, args.frozen_by)
    except (OSError, ValueError, KeyError, FreezeRefused) as error:
        print(f"rest_pose: {error}")
        return 2
    print(json.dumps(entry["values"], sort_keys=True))
    print(f"froze {entry['config']} {entry['version'][0]} -> {entry['version'][1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
