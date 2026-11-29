"""Matched, missing and misregistered synthetic preposition plans."""

import math

import numpy as np

from kedalion.sim.whole_arm_gauge import POSE_TOL_M


def registration_cases(distance_m, yaw_rad):
    """Interleave four horizontal displacements between the earlier compass bearings."""
    if not math.isfinite(distance_m) or distance_m <= 0 or not 0 < yaw_rad <= math.pi:
        raise ValueError("expected positive translation and yaw scales")
    out = [("nominal", (0.0, 0.0), 0.0)]
    for i in range(4):
        bearing = math.tau * (1 + 4 * i) / 16
        shift = distance_m * math.cos(bearing), distance_m * math.sin(bearing)
        out.append((f"shift-{i}", shift, yaw_rad if i % 2 == 0 else -yaw_rad))
    return out


def inverse_mount(shift_xy, yaw):
    """Invert a rotation about the existing pivot, followed by a world-frame translation."""
    v = np.asarray(shift_xy, dtype=float)
    if v.shape != (2,) or not np.isfinite(v).all() or not math.isfinite(yaw):
        raise ValueError("expected a finite horizontal translation and yaw")
    c, s = math.cos(yaw), math.sin(yaw)
    return (-c * v[0] - s * v[1], s * v[0] - c * v[1]), -yaw


def delivery(route_clear, marker_m):
    """Use the existing numerical FK witness precision to score a planned model path."""
    if route_clear is None and marker_m is None:
        return "unserved"
    if (
        not isinstance(route_clear, (bool, np.bool_))
        or marker_m is None
        or not math.isfinite(marker_m)
        or marker_m < 0
    ):
        raise ValueError("expected both observed outcomes, or both absent")
    reached = marker_m <= POSE_TOL_M
    if route_clear:
        return "target_and_route" if reached else "route_only"
    return "target_only" if reached else "neither"
