"""Measure modeled opposing tip spans and signed distances to a virtual width gauge."""

from __future__ import annotations

import math
from pathlib import Path

import mujoco
import numpy as np

from kedalion.sim.model import MOTORS, _compile


def _point(value):
    arr = np.asarray(value, dtype=np.float64)
    if arr.shape != (3,) or not np.isfinite(arr).all():
        raise ValueError("expected three finite world coordinates in metres")
    return arr


def _radius(value):
    if not np.isfinite(value) or value <= 0:
        raise ValueError("expected a positive finite radius or diameter")
    return float(value)


def surface_gap(a, b, radius_a, radius_b):
    return float(np.linalg.norm(_point(b) - _point(a)) - _radius(radius_a) - _radius(radius_b))


def tangent_center(a, b, radius_a, radius_b, diameter):
    """Center on the line between two externally tangent tip spheres."""
    gap = surface_gap(a, b, radius_a, radius_b)
    diameter = _radius(diameter)
    delta = _point(b) - _point(a)
    dist = float(np.linalg.norm(delta))
    if dist == 0 or not math.isclose(gap, diameter, rel_tol=0, abs_tol=32 * math.ulp(dist)):
        raise ValueError("tip gap differs from the supplied gauge diameter")
    return _point(a) + delta * ((radius_a + diameter / 2) / dist)


def angle_grid(lower, upper, step):
    if not all(math.isfinite(x) for x in (lower, upper, step)) or upper <= lower or step <= 0:
        raise ValueError("need finite increasing endpoints and a positive angular increment")
    angles = lower + np.arange(math.ceil((upper - lower) / step), dtype=float) * step
    return np.append(angles[angles < upper], upper)


def crossing_angles(angles, difference):
    """Find exact sampled zeroes and every sign change bracketed by the supplied grid."""
    grid = np.asarray(angles, dtype=float)
    if (
        grid.ndim != 1
        or len(grid) < 2
        or not np.isfinite(grid).all()
        or not np.all(np.diff(grid) > 0)
    ):
        raise ValueError("expected an increasing, finite angular grid")

    def evaluate(x):
        value = float(difference(x))
        if not math.isfinite(value):
            raise ValueError("nonfinite span or gauge diameter")
        return value

    vals = [evaluate(x) for x in grid]
    roots = []
    for index, (angle, value) in enumerate(zip(grid, vals, strict=True)):
        if value == 0:
            roots.append(float(angle))
        if index == 0 or value == 0 or vals[index - 1] == 0 or (vals[index - 1] > 0) == (value > 0):
            continue
        low, high = float(grid[index - 1]), float(angle)
        low_value, high_value = vals[index - 1], value
        while True:
            mid = (low + high) / 2
            if mid == low or mid == high:
                roots.append(low if abs(low_value) <= abs(high_value) else high)
                break
            mid_value = evaluate(mid)
            if mid_value == 0:
                roots.append(mid)
                break
            if (mid_value > 0) == (low_value > 0):
                low, low_value = mid, mid_value
            else:
                high, high_value = mid, mid_value
    return roots


class GaugeModel:
    """One pinned arm plus an in-memory static analysis sphere. No dynamics step is executed."""

    def __init__(self, xml, *, diameter_m):
        self.radius = _radius(diameter_m) / 2
        spec = mujoco.MjSpec.from_file(str(Path(xml).resolve()))
        gauge = spec.worldbody.add_body(name="width_gauge_body", mocap=True)
        gauge.add_geom(
            name="width_gauge", type=mujoco.mjtGeom.mjGEOM_SPHERE, size=[self.radius, 0, 0]
        )
        self.model = _compile(spec)
        self.data = mujoco.MjData(self.model)
        self.gauge = self.model.geom("width_gauge").id
        self.mocap = int(self.model.body("width_gauge_body").mocapid[0])
        self.jaw_range = tuple(self.model.joint("gripper").range)
        self.address = [int(self.model.joint(k).qposadr[0]) for k in MOTORS]
        self.tips = {
            side: [self.model.geom(f"{side}_jaw_sph_tip{i}").id for i in (1, 2, 3)]
            for side in ("fixed", "moving")
        }
        self.collision_geoms = {
            side: [
                i
                for i in range(self.model.ngeom)
                if self.model.geom_bodyid[i] == self.model.geom_bodyid[ids[0]]
                and (self.model.geom_contype[i] or self.model.geom_conaffinity[i])
            ]
            for side, ids in self.tips.items()
        }

    def _pose(self, angle, body):
        q = np.asarray((*body, angle), dtype=float)
        if q.shape != (len(MOTORS),) or not np.isfinite(q).all():
            raise ValueError("expected six finite model angles")
        if not self.jaw_range[0] <= angle <= self.jaw_range[1]:
            raise ValueError("jaw angle outside the XML joint range")
        self.data.qpos[self.address] = q
        mujoco.mj_forward(self.model, self.data)

    def tip_geometry(self, angle, body_angles=(0, 0, 0, 0, 0)):
        self._pose(angle, body_angles)
        result = {"gripperframe_m": self.data.site("gripperframe").xpos.copy()}
        for side, ids in self.tips.items():
            result[side + "_centers_m"] = self.data.geom_xpos[ids].copy()
            result[side + "_radii_m"] = self.model.geom_size[ids, 0].copy()
        offsets = result["fixed_centers_m"][:, None, :] - result["moving_centers_m"][None, :, :]
        result["surface_gaps_m"] = (
            np.linalg.norm(offsets, axis=-1)
            - result["fixed_radii_m"][:, None]
            - result["moving_radii_m"][None, :]
        )
        return result

    def probe_gauge(self, angle, center, body_angles=(0, 0, 0, 0, 0)):
        self._pose(angle, body_angles)
        if center is None:
            return {"gauge_present": False, "fixed": None, "moving": None}
        self.data.mocap_pos[self.mocap] = _point(center)
        mujoco.mj_forward(self.model, self.data)
        results = {"gauge_present": True}
        for side, ids in self.collision_geoms.items():
            rows = []
            for geom in ids:
                upper = (
                    np.linalg.norm(self.data.geom_xpos[geom] - center)
                    + self.model.geom_rbound[geom]
                    + self.radius
                )
                distance = mujoco.mj_geomDistance(
                    self.model, self.data, self.gauge, geom, upper, None
                )
                rows.append(
                    {
                        "geom_id": int(geom),
                        "name": self.model.geom(geom).name,
                        "type": int(self.model.geom_type[geom]),
                        "distance_m": float(distance),
                    }
                )
            results[side] = rows
        return results
