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
