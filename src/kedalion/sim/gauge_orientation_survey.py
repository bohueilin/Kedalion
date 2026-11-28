"""Sample and test receiver jaw orientations about a fixed, generated sphere center."""

from __future__ import annotations

import mujoco
import numpy as np


def rotations(seed, count):
    if type(seed) is not int or seed < 0 or type(count) is not int or count < 1:
        raise ValueError("expected a nonnegative integer seed and a positive draw count")
    raw = np.random.default_rng(seed).normal(size=(count, 4))
    unit = raw / np.linalg.norm(raw, axis=1, keepdims=True)
    unit[unit[:, 0] < 0] *= -1
    return unit


def rotation_matrix(quat):
    q = np.asarray(quat, dtype=float)
    if q.shape != (4,) or not np.isfinite(q).all() or abs(q @ q - 1) > 32 * np.finfo(float).eps:
        raise ValueError("expected a finite scalar-first unit quaternion")
    r = np.empty(9)
    mujoco.mju_quat2Mat(r, q)
    return r.reshape(3, 3)


def set_receiver_rotation(plant, rotation):
    """Set both static recipient bodies from the original donor transforms, without accumulation."""
    m = plant.model
    r = np.asarray(rotation, dtype=float)
    eps = 32 * np.finfo(float).eps
    if (
        r.shape != (3, 3)
        or not np.isfinite(r).all()
        or not np.allclose(r.T @ r, np.eye(3), atol=eps, rtol=0)
        or abs(np.linalg.det(r) - 1) > eps
    ):
        raise ValueError("expected a proper rotation matrix")
    for side in ("fixed", "moving"):
        donor = m.body("donor_" + side)
        receiver = m.body("receiver_" + side)
        receiver.pos[:] = plant.center + r @ (donor.pos - plant.center)
        original = np.empty(9)
        mujoco.mju_quat2Mat(original, donor.quat)
        quat = np.empty(4)
        mujoco.mju_mat2Quat(quat, (r @ original.reshape(3, 3)).ravel())
        receiver.quat[:] = quat


def select_cases(ids, minimum_signed_m, *, held_start, max_each):
    ids = np.asarray(ids)
    distances = np.asarray(minimum_signed_m, dtype=float)
    if (
        ids.ndim != 1
        or not np.issubdtype(ids.dtype, np.integer)
        or not np.array_equal(ids, np.arange(len(ids)))
        or distances.shape != ids.shape
        or not np.isfinite(distances).all()
        or type(held_start) is not int
        or not 0 < held_start < len(ids)
        or type(max_each) is not int
        or max_each < 1
    ):
        raise ValueError("require an ordered complete finite survey and a disjoint held-out split")
    held = ids >= held_start
    return {
        "disjoint": ids[held & (distances > 0)][:max_each].tolist(),
        "intersecting": ids[held & (distances < 0)][:max_each].tolist(),
    }
