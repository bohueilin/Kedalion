"""Sim-only planar displacement allowances for already sampled four-family cage margins."""

import math

import numpy as np


def displacement(translation_xy_m, yaw_rad, root_radius_m):
    """Upper-bound movement of a right-arm point under an error in the planar mount."""
    xy = np.asarray(translation_xy_m, dtype=float)
    if (
        xy.shape != (2,)
        or not np.isfinite(xy).all()
        or not math.isfinite(yaw_rad)
        or not math.isfinite(root_radius_m)
        or root_radius_m <= 0
    ):
        raise ValueError("expected a finite planar error and a positive root radius")
    wrapped = math.remainder(yaw_rad, math.tau)
    return math.hypot(*xy) + 2 * root_radius_m * abs(math.sin(wrapped / 2))


def seed_ranks(values_m):
    """Each independent noise seed supplies one worst-case registration across matched mounts."""
    values = np.asarray(values_m, dtype=float)
    if (
        values.ndim != 2
        or min(values.shape) < 1
        or not np.isfinite(values).all()
        or (values < 0).any()
    ):
        raise ValueError("expected finite nonnegative displacements by seed and mount")
    return np.sort(values.max(axis=1))


def admissible(margins_m, allowance_m, native_penetration):
    """Screen a sampled nominal route after charging the allowance to the moving families."""
    moving = ("inter_arm", "gripper_gripper")
    fixed = ("table_link", "table_jaw")
    if (
        set(margins_m) != {*fixed, *moving}
        or not all(math.isfinite(v) for v in margins_m.values())
        or not math.isfinite(allowance_m)
        or allowance_m < 0
    ):
        raise ValueError("expected four finite signed margins and a nonnegative allowance")
    return (
        not native_penetration
        and all(margins_m[k] > 0 for k in fixed)
        and all(margins_m[k] > allowance_m for k in moving)
    )
