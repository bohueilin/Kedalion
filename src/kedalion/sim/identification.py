"""Per-unit body-joint identification from owner-observed gripper positions (Table 9).

The gripperframe site is upstream of the jaw hinge: its XYZ cannot identify jaw endpoints.
This fitter therefore reports only the five body joints, never an inferred jaw calibration.
"""

from __future__ import annotations

import itertools
import math

import mujoco
import numpy as np

from kedalion.sim.model import MOTORS, JointMapping, lerobot_to_model


def fit_body_map(model, poses, initial):
    """Fit signs and offsets, starting at the identity assumption for every sign candidate.

    Enumerating the discrete signs avoids relaxing them into arbitrary scale factors. The
    damped least-squares step uses MuJoCo's analytic position Jacobian. Machine precision
    controls numerical convergence; physical acceptance is evaluated separately in mm.
    """
    if not poses:
        raise ValueError("joint mapping needs reference poses")
    expected = set(JointMapping.single(initial).lerobot_keys())
    if any(set(p["q"]) != expected for p in poses):
        raise ValueError("every reference needs all calibrated .pos keys")
    q = np.asarray([lerobot_to_model(p["q"], JointMapping.single(initial)) for p in poses])
    target = np.asarray([p["gripper_position_m"] for p in poses], dtype=float)
    if target.shape != (len(poses), 3) or not np.isfinite(target).all() or not np.isfinite(q).all():
        raise ValueError("joint positions and gripper XYZ must be finite triples")
    # The fitted offsets are relative to the identity body map, irrespective of prior edits.
    q[:, :-1] = [[math.radians(p["q"][m + ".pos"]) for m in MOTORS[:-1]] for p in poses]
    data = mujoco.MjData(model)
    site = model.site("gripperframe").id
    jac = np.zeros((3, model.nv))
    eps = np.sqrt(np.finfo(float).eps)

    def residual(signs, offsets):
        errors, jacobians = [], []
        for values, xyz in zip(q, target, strict=True):
            data.qpos[:] = values
            data.qpos[:-1] = signs * values[:-1] + offsets
            mujoco.mj_forward(model, data)
            errors.extend(data.site_xpos[site] - xyz)
            mujoco.mj_jacSite(model, data, jac, None, site)
            jacobians.extend(jac[:, :-1].copy())
        return np.asarray(errors), np.asarray(jacobians)

    best = None
    for candidate in itertools.product((1.0, -1.0), repeat=len(MOTORS) - 1):
        signs, offsets = np.asarray(candidate), np.zeros(len(candidate))
        error, matrix = residual(signs, offsets)
        # Iteration count is a numerical-work budget, not a measured or acceptance threshold.
        for _ in range(128):
            step = np.linalg.lstsq(matrix, -error, rcond=None)[0]
            if np.linalg.norm(step) <= eps:
                break
            scale = 1.0
            while scale > np.finfo(float).eps:
                trial = offsets + scale * step
                updated, derivative = residual(signs, trial)
                if np.linalg.norm(updated) < np.linalg.norm(error):
                    offsets, error, matrix = trial, updated, derivative
                    break
                scale /= 2
            else:
                break
        norm = np.linalg.norm(error)
        if best is None or norm < best[0]:
            best = (norm, signs, offsets, error, matrix)
    _, signs, offsets, error, matrix = best
    if np.linalg.matrix_rank(matrix) < len(MOTORS) - 1:
        raise ValueError("insufficient reference-pose excitation to identify body joint offsets")
    return {
        "body_map": {
            motor: {"scale": float(sign), "offset_rad": math.remainder(float(offset), math.tau)}
            for motor, sign, offset in zip(MOTORS[:-1], signs, offsets, strict=True)
        },
        "residuals_mm": (np.linalg.norm(error.reshape(-1, 3), axis=1) * 1000).tolist(),
        "jacobian_rank": int(np.linalg.matrix_rank(matrix)),
        "jacobian_condition": float(np.linalg.cond(matrix)),
    }
