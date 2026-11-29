"""Swept S9 geometry bounds for piecewise-linear paths in a centered, hinge-only model."""

import math

import mujoco
import numpy as np


def _up(value):
    return np.where(value == 0, 0.0, np.nextafter(value, np.inf))


def _shape_radius(model, g):
    kind = mujoco.mjtGeom(int(model.geom_type[g]))
    types = mujoco.mjtGeom
    size = model.geom_size[g]
    if kind == types.mjGEOM_MESH:
        mesh = model.geom_dataid[g]
        addr, count = model.mesh_vertadr[mesh], model.mesh_vertnum[mesh]
        shape = max(math.hypot(*v) for v in model.mesh_vert[addr : addr + count])
    elif kind in (types.mjGEOM_BOX, types.mjGEOM_CYLINDER):
        shape = math.hypot(*size)
    elif kind == types.mjGEOM_SPHERE:
        shape = size[0]
    elif kind == types.mjGEOM_ELLIPSOID:
        shape = max(size)
    elif kind == types.mjGEOM_CAPSULE:
        shape = math.nextafter(size[0] + size[1], math.inf)
    else:
        raise ValueError("unsupported bounded geometry")
    return math.nextafter(max(shape, model.geom_rbound[g]), math.inf)


def geometry_hinge_radii(model, geom_ids):
    """Maximum radius of each checked geom around every ancestor hinge pivot."""
    if not np.all(model.jnt_type == mujoco.mjtJoint.mjJNT_HINGE) or np.any(model.jnt_pos):
        raise ValueError("requires an all-hinge model with joints at their body origins")
    radii = np.zeros((model.ngeom, model.nq))
    for g in set(geom_ids):
        if not isinstance(g, (int, np.integer)) or not 0 <= g < model.ngeom:
            raise ValueError("invalid geometry ID")
        b = model.geom_bodyid[g]
        plane = model.geom_type[g] == mujoco.mjtGeom.mjGEOM_PLANE
        length = 0.0 if plane else _shape_radius(model, g)
        length = math.nextafter(
            length + math.nextafter(math.hypot(*model.geom_pos[g]), math.inf), math.inf
        )
        while b:
            for j in range(model.body_jntadr[b], model.body_jntadr[b] + model.body_jntnum[b]):
                if plane:
                    raise ValueError("a moving infinite plane has no finite travel bound")
                radii[g, model.jnt_qposadr[j]] = length
            link = math.nextafter(math.hypot(*model.body_pos[b]), math.inf)
            length = math.nextafter(length + link, math.inf)
            b = model.body_parentid[b]
    return radii


def pair_family_coefficients(radii, pairs, names):
    """Keep the nondominated pair coefficients for each class's maximum travel."""
    result = []
    for name in names:
        v = np.asarray([_up(radii[a] + radii[b]) for tag, a, b in pairs if name == tag])
        if not len(v):
            raise ValueError("each distance family needs a geometry pair")
        v = np.unique(v, axis=0)
        keep = [not np.any(np.all(v >= row, axis=1) & np.any(v > row, axis=1)) for row in v]
        result.append(v[keep])
    return tuple(result)


def interval_lower_bounds(first, last, dq, coefficients):
    """Family clearance lower bounds from distances at the two enclosing endpoints."""
    a, b = np.asarray(first, dtype=float), np.asarray(last, dtype=float)
    delta = _up(np.abs(np.asarray(dq, dtype=float)))
    if (
        a.shape != (len(coefficients),)
        or a.shape != b.shape
        or not np.isfinite((a, b)).all()
        or delta.ndim != 1
        or not np.isfinite(delta).all()
    ):
        raise ValueError("invalid endpoints or joint increments")
    bounds = []
    for family in coefficients:
        terms = _up(family * delta)
        lengths = np.zeros(len(family))
        for col in terms.T:
            lengths = _up(lengths + col)
        bounds.append(_up(max(lengths) / 2))
    return np.nextafter(np.minimum(a, b) - bounds, -np.inf)


def subdivide(q0, q1, observe, coefficients, holds, *, max_depth):
    """Cover a whole linear segment, preserving every leaf in a dyadic partition."""
    q0, q1 = np.asarray(q0, dtype=float), np.asarray(q1, dtype=float)
    holds = np.asarray(holds, dtype=float)
    if (
        type(max_depth) is not int
        or max_depth < 0
        or q0.shape != q1.shape
        or q0.ndim != 1
        or not np.isfinite((q0, q1)).all()
        or holds.shape != (len(coefficients),)
        or not np.isfinite(holds).all()
    ):
        raise ValueError("invalid interval or finite refinement budget")
    total = 1 << max_depth
    samples = {0: (q0, observe(q0)), total: (q1, observe(q1))}
    leaves = []

    def visit(left, right, depth):
        x, a = samples[left]
        y, b = samples[right]
        low = interval_lower_bounds(a, b, y - x, coefficients)
        if np.any(a < holds) or np.any(b < holds):
            status = "sampled_hold"
        elif np.all(low > holds):
            status = "covered"
        elif depth == max_depth:
            status = "unresolved"
        else:
            mid = (left + right) // 2
            q = q0 + (q1 - q0) * (mid / total)
            samples[mid] = (q, observe(q))
            visit(left, mid, depth + 1)
            visit(mid, right, depth + 1)
            return
        leaves.append(
            dict(
                left=left,
                right=right,
                depth=depth,
                status=status,
                lower_m=low.tolist(),
                first_m=np.asarray(a).tolist(),
                last_m=np.asarray(b).tolist(),
            )
        )

    visit(0, total, 0)
    return leaves
