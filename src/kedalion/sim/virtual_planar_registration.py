"""Estimate a proper planar rigid transform from known synthetic point correspondences."""

import math

import numpy as np


def project(local_xy, fit):
    """Apply the forward transform to independent mount-local points."""
    xy = np.asarray(local_xy, dtype=float)
    if xy.ndim != 2 or xy.shape[1] != 2 or not np.isfinite(xy).all():
        raise ValueError("expected finite planar points")
    offset = np.asarray(fit["translation_xy_m"], dtype=float)
    yaw = fit["yaw_rad"]
    if offset.shape != (2,) or not np.isfinite(offset).all() or not math.isfinite(yaw):
        raise ValueError("expected finite planar translation and yaw")
    c, s = math.cos(yaw), math.sin(yaw)
    return xy @ np.array([[c, s], [-s, c]]) + offset


def estimate(local_xy, observed_xy):
    """Minimize squared paired-point error, allowing translation and proper rotation."""
    x, y = (np.asarray(v, dtype=float) for v in (local_xy, observed_xy))
    if (
        x.ndim != 2
        or x.shape != y.shape
        or x.shape[1] != 2
        or len(x) < 2
        or not np.isfinite((x, y)).all()
    ):
        raise ValueError("expected at least two finite paired XY correspondences")
    cx, cy = x.mean(axis=0), y.mean(axis=0)
    u, v = x - cx, y - cy
    dot = float(np.sum(u * v))
    cross = float(np.sum(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]))
    if math.hypot(dot, cross) <= np.finfo(float).eps * np.linalg.norm(u) * np.linalg.norm(v):
        raise ValueError("observed correspondences do not identify a planar yaw")
    yaw = math.atan2(cross, dot)
    fit = {"yaw_rad": yaw, "translation_xy_m": [0.0, 0.0]}
    fit["translation_xy_m"] = (cy - project(cx[None], fit)[0]).tolist()
    fit["fit_error_m"] = np.linalg.norm(project(x, fit) - y, axis=1).tolist()
    return fit
