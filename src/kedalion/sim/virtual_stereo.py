"""Reconstruct a named model point from ideal synthetic pinhole correspondences."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np


def _vector(value, size):
    a = np.asarray(value, dtype=float)
    if a.shape != (size,) or not np.isfinite(a).all():
        raise ValueError(f"expected {size} finite coordinates")
    return a


def _unit(v):
    length = np.linalg.norm(v)
    if not np.isfinite(length) or length == 0:
        raise ValueError("camera direction or up vector is degenerate")
    return v / length


@dataclass(frozen=True)
class VirtualCamera:
    center: np.ndarray
    world_to_camera: np.ndarray
    size: tuple[int, int]
    focal: np.ndarray
    principal: np.ndarray

    @classmethod
    def look_at(cls, center, target, up, size, focal, principal):
        """Build a pinhole with right, down and forward axes as matrix rows."""
        center = _vector(center, 3)
        forward = _unit(_vector(target, 3) - center)
        right = _unit(np.cross(forward, _vector(up, 3)))
        rotation = np.stack((right, np.cross(forward, right), forward))
        if len(size) != 2 or any(type(s) is not int or s < 1 for s in size):
            raise ValueError("expected positive integer image dimensions")
        focal = _vector(focal, 2)
        if (focal <= 0).any():
            raise ValueError("expected positive pixel focal lengths")
        return cls(center, rotation, tuple(size), focal, _vector(principal, 2))

    def project(self, point):
        """Continuous pixel (u, v), or None for a point behind the optical plane."""
        x, y, z = self.world_to_camera @ (_vector(point, 3) - self.center)
        if z <= 0:
            return None
        return self.principal + self.focal * [x / z, y / z]

    def ray(self, pixel):
        x, y = (_vector(pixel, 2) - self.principal) / self.focal
        return _unit(self.world_to_camera.T @ [x, y, 1.0])

    def rotated_local_y(self, degrees):
        """Rotate the assumed optical frame about its own +Y, holding its centre fixed."""
        if not math.isfinite(degrees):
            raise ValueError("expected a finite calibration perturbation")
        c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
        local = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        return replace(self, world_to_camera=local.T @ self.world_to_camera)


def triangulate(cameras, pixels):
    """Use one or two views and retain an explicit outcome for unobservable points."""
    if len(cameras) not in (1, 2) or len(cameras) != len(pixels):
        raise ValueError("expected corresponding pixels for one or two virtual views")
    result = {"position_m": None, "rank": None, "condition": None, "acute_ray_angle_deg": None}
    if any(p is None for p in pixels):
        return result | {"status": "BEHIND_CAPTURE"}
    rays = []
    for cam, p in zip(cameras, pixels, strict=True):
        p = _vector(p, 2)
        if (p < 0).any() or (p >= cam.size).any():
            return result | {"status": "OUTSIDE_IMAGE"}
        rays.append(cam.ray(p))
    if len(rays) == 2:
        a, b = rays
        result["acute_ray_angle_deg"] = math.degrees(
            math.atan2(np.linalg.norm(np.cross(a, b)), abs(a @ b))
        )
    # Least-squares distance to the two viewing lines. Stacking the projectors
    # directly avoids squaring the condition number in the normal equations.
    projections = [np.eye(3) - np.outer(ray, ray) for ray in rays]
    rhs = np.concatenate([p @ c.center for p, c in zip(projections, cameras, strict=True)])
    point, _, rank, singular = np.linalg.lstsq(np.vstack(projections), rhs, rcond=None)
    result["rank"] = int(rank)
    if len(cameras) == 1 or np.array_equal(cameras[0].center, cameras[1].center) or rank < 3:
        return result | {"status": "UNOBSERVABLE"}
    result["condition"] = float(singular[0] / singular[-1])
    if any(cam.project(point) is None for cam in cameras):
        return result | {"status": "BEHIND_RECONSTRUCTION"}
    return result | {"status": "RECONSTRUCTED", "position_m": point.tolist()}
