"""Planar mount perturbations and model-only right-arm displacement bounds."""

import math

import mujoco
import numpy as np


def placements(distance_m, yaw_rad):
    if not math.isfinite(distance_m) or distance_m <= 0 or not 0 < yaw_rad <= math.pi:
        raise ValueError("expected a positive translation scale and yaw through half a turn")
    t = math.sqrt(0.5)
    offsets = {
        "zero": (0, 0),
        "east": (1, 0),
        "northeast": (t, t),
        "north": (0, 1),
        "northwest": (-t, t),
        "west": (-1, 0),
        "southwest": (-t, -t),
        "south": (0, -1),
        "southeast": (t, -t),
    }
    return [
        (f"{name}-{angle}", distance_m * x, distance_m * y, psi)
        for name, (x, y) in offsets.items()
        for angle, psi in [("zero", 0.0), ("positive", yaw_rad), ("negative", -yaw_rad)]
    ]


def shifted_points(world, pivot_xy, delta_xy, yaw_rad):
    """Move a set of points rigidly about a named planar pivot, followed by translation."""
    points = np.asarray(world, dtype=float)
    pivot = np.asarray(pivot_xy, dtype=float)
    delta = np.asarray(delta_xy, dtype=float)
    if (
        points.ndim != 2
        or points.shape[1] != 3
        or pivot.shape != (2,)
        or delta.shape != (2,)
        or not np.isfinite(points).all()
        or not np.isfinite((pivot, delta)).all()
        or not math.isfinite(yaw_rad)
    ):
        raise ValueError("expected finite XYZ points, planar displacements and yaw")
    c, s = math.cos(yaw_rad), math.sin(yaw_rad)
    xy = (points[:, :2] - pivot) @ np.array([[c, s], [-s, c]]) + pivot + delta
    return np.column_stack((xy, points[:, 2]))


def root_radii(model, root_name, ids):
    """Enclose each right-side shape about the mount, using the entire moving ancestry."""
    root = model.body(root_name).id
    out = {}

    def up_norm(vec):
        return math.nextafter(math.hypot(*vec), math.inf)

    for g in sorted(set(ids)):
        b = model.geom_bodyid[g]
        if model.geom_rbound[g] <= 0:
            raise ValueError("bounded geometry is required for the moving arm")
        box = model.geom_aabb[g]
        radius = math.nextafter(
            max(model.geom_rbound[g], up_norm(box[:3]) + up_norm(box[3:])), math.inf
        )
        radius = math.nextafter(radius + up_norm(model.geom_pos[g]), math.inf)
        while b != root:
            if b == 0:
                raise ValueError("geometry is outside the named mount")
            if model.body_mocapid[b] >= 0:
                raise ValueError("moving mount bounds require fixed body offsets")
            for j in range(model.body_jntadr[b], model.body_jntadr[b] + model.body_jntnum[b]):
                if model.jnt_type[j] != int(mujoco.mjtJoint.mjJNT_HINGE) or np.any(
                    model.jnt_pos[j]
                ):
                    raise ValueError("requires centered hinges along the geometry ancestry")
            radius = math.nextafter(radius + up_norm(model.body_pos[b]), math.inf)
            b = model.body_parentid[b]
        out[g] = radius
    return out


def coverage_budget(margins, root_radius, distance_m, yaw_rad):
    moving = ("inter_arm", "gripper_gripper")
    if (
        set(margins) != {"table_link", "table_jaw", *moving}
        or set(root_radius) != set(moving)
        or not all(math.isfinite(v) for v in margins.values())
        or not all(math.isfinite(r) and r > 0 for r in root_radius.values())
        or not math.isfinite(distance_m)
        or distance_m < 0
        or not abs(yaw_rad) <= math.pi
    ):
        raise ValueError("expected finite four-family margins, radii and planar displacements")
    budget = {
        k: math.nextafter(distance_m + 2 * R * abs(math.sin(yaw_rad / 2)), math.inf)
        for k, R in root_radius.items()
    }
    slack = {k: math.nextafter(v - budget.get(k, 0), -math.inf) for k, v in margins.items()}
    nominal = all(v > 0 for v in margins.values())
    translation = min(margins[k] for k in moving) if nominal else None
    yaw = (
        min(2 * math.asin(min(1, margins[k] / (2 * root_radius[k]))) for k in moving)
        if nominal
        else None
    )
    return {
        "covered": all(v > 0 for v in slack.values()),
        "displacement_upper_m": budget,
        "remaining_lower_margin_m": slack,
        "pure_translation_m": translation,
        "pure_yaw_rad": yaw,
    }
