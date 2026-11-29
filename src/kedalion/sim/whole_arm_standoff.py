"""Compare pre-contact poses and reversible joint routes in the full two-arm model."""

import numpy as np


def standoff_target(position, rotation, gauge_center, offset_m):
    """Withdraw the receiver along its gauge-to-body-origin ray in the donor frame."""
    p = np.asarray(position, dtype=float)
    c = np.asarray(gauge_center, dtype=float)
    r = np.asarray(rotation, dtype=float)
    if p.shape != (3,) or c.shape != (3,) or not np.isfinite((p, c)).all():
        raise ValueError("expected finite body and gauge positions")
    if (
        r.shape != (3, 3)
        or not np.isfinite(offset_m)
        or not np.allclose(r.T @ r, np.eye(3), atol=64 * np.finfo(float).eps, rtol=0)
        or abs(np.linalg.det(r) - 1) > 64 * np.finfo(float).eps
    ):
        raise ValueError("expected a relative rotation and finite signed offset")
    ray = p - c
    length = np.linalg.norm(ray)
    if length == 0:
        raise ValueError("the gauge-to-body ray is undefined")
    return p + float(offset_m) * ray / length, r.copy()


def route(neutral, target, order, subdivisions):
    """Approach using two serial segments or one simultaneous segment of equal duration."""
    start = np.asarray(neutral, dtype=float)
    stop = np.asarray(target, dtype=float)
    if (
        start.shape != (12,)
        or stop.shape != (12,)
        or not np.isfinite((start, stop)).all()
        or type(subdivisions) is not int
        or subdivisions < 1
    ):
        raise ValueError("expected finite two-arm poses and positive subdivisions")
    if not np.array_equal(start[[5, 11]], stop[[5, 11]]):
        raise ValueError("both model jaw angles must remain fixed")
    if order == "together":
        return np.linspace(start, stop, 2 * subdivisions + 1)
    if order == "donor_then_receiver":
        corner = np.r_[stop[:6], start[6:]]
    elif order == "receiver_then_donor":
        corner = np.r_[start[:6], stop[6:]]
    else:
        raise ValueError("unknown approach order")
    return np.vstack(
        (
            np.linspace(start, corner, subdivisions + 1),
            np.linspace(corner, stop, subdivisions + 1)[1:],
        )
    )


def route_score(minimum_m, hold_bits, native_counts, pose_witness):
    """A successful route reaches the pose and every sampled state passes both geometry checks."""
    d = np.asarray(minimum_m, dtype=float)
    h = np.asarray(hold_bits)
    n = np.asarray(native_counts)
    if (
        d.ndim != 2
        or not len(d)
        or d.shape[1] != 4
        or not np.isfinite(d).all()
        or h.shape != (len(d),)
        or n.shape != (len(d), 3)
        or not np.issubdtype(h.dtype, np.integer)
        or not np.issubdtype(n.dtype, np.integer)
        or (h < 0).any()
        or (h > 15).any()
        or (n < 0).any()
    ):
        raise ValueError("expected per-sample four-family distances, HOLD bits and native counts")
    denied = (h != 0) | np.any(n > 0, axis=1)
    first = np.flatnonzero(denied)
    return {
        "eligible": bool(pose_witness and not len(first)),
        "geometry_clear": not len(first),
        "terminal_eligible": bool(pose_witness and not denied[-1]),
        "first_denied_index": int(first[0]) if len(first) else None,
        "minimum_m": np.min(d, axis=0).tolist(),
    }
