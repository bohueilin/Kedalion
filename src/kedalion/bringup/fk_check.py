"""Cage acceptance: FK of the gripper frame vs a tape-measured position (Table 9, Table 8d #6).

Positions are expressed in the model's `baseframe` site frame, in metres; the measured points
are taken from the physical base mark with the same axes (docs/protocols/commissioning.md).
Sim-only quantity on one side, measurement on the other; the residual is computed, not claimed.
"""

from __future__ import annotations

from collections.abc import Sequence

import mujoco
import numpy as np


def gripper_points(model: mujoco.MjModel, qpos_list: Sequence[Sequence[float]]) -> list[np.ndarray]:
    data = mujoco.MjData(model)
    base = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "baseframe")
    grip = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "gripperframe")
    points = []
    for qpos in qpos_list:
        data.qpos[:] = qpos
        mujoco.mj_kinematics(model, data)
        rotation = data.site_xmat[base].reshape(3, 3)
        points.append(rotation.T @ (data.site_xpos[grip] - data.site_xpos[base]))
    return points


def max_residual_mm(fk_m: Sequence[np.ndarray], measured_m: Sequence[Sequence[float]]) -> float:
    if len(fk_m) != len(measured_m):
        raise ValueError("one measured point per FK pose")
    return (
        max(
            float(np.linalg.norm(np.asarray(f) - np.asarray(m)))
            for f, m in zip(fk_m, measured_m, strict=True)
        )
        * 1000.0
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Compute step 25 fresh pose residuals using the two frozen maps."""
    import argparse
    import csv
    import json
    from pathlib import Path

    from kedalion.bringup.config import Block1Config
    from kedalion.bringup.joint_map import MAPPING, MODEL, require_identified_unit
    from kedalion.sim.engine import engine_record
    from kedalion.sim.hygiene import ModelSettings
    from kedalion.sim.model import (
        JointMapping,
        file_sha256,
        lerobot_to_model,
        load_arm,
        load_unit_maps,
    )

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--left", required=True, type=Path)
    parser.add_argument("--right", required=True, type=Path)
    args = parser.parse_args(argv)
    root = Path.cwd()
    settings = ModelSettings.from_yaml(root / MODEL)
    units = load_unit_maps(root / MAPPING)
    minimum = Block1Config.from_yaml(root / "configs/bringup/block1.yaml").cage_acceptance.min_poses
    model = load_arm(settings.xml)
    maxima = {}
    for side, path in (("left", args.left), ("right", args.right)):
        require_identified_unit(root, side, units[side])
        mapping = JointMapping.single(units[side])
        with path.open(encoding="utf-8", newline="") as source:
            rows = list(csv.DictReader(source))
        if len(rows) < minimum:
            parser.error(f"{side}: need at least {minimum} fresh poses (Table 9)")
        qpos = [lerobot_to_model(row, mapping) for row in rows]
        measured = [[float(row[axis]) for axis in ("x_m", "y_m", "z_m")] for row in rows]
        if not np.isfinite(qpos).all() or not np.isfinite(measured).all():
            parser.error(f"{side}: every pose needs finite joint positions and measured XYZ")
        maxima[side] = max_residual_mm(gripper_points(model, qpos), measured)
    report = {
        "engine": engine_record(),
        "xml_sha256": file_sha256(settings.xml),
        "per_unit_max_mm": maxima,
        "max_residual_mm": max(maxima.values()),
    }
    print(json.dumps(report, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
