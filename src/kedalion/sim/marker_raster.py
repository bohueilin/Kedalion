"""Ray-render ideal markers against model visual geometry and locate colours in RGB arrays."""

from __future__ import annotations

import math

import mujoco
import numpy as np


def _color(value):
    if len(value) != 3 or any(type(x) is not int or not 0 <= x <= 255 for x in value):
        raise ValueError("expected three integer RGB channels in [0,255]")
    return tuple(value)


def detect_markers(image, colors):
    """Accept exactly one 8-connected component of a named color anywhere in the image."""
    if (
        not isinstance(image, np.ndarray)
        or image.ndim != 3
        or image.shape[2] != 3
        or image.dtype != np.uint8
    ):
        raise ValueError("marker detection needs a three-channel uint8 raster")
    if not colors or len({_color(c) for c in colors.values()}) != len(colors):
        raise ValueError("each marker needs a distinct color")
    result = {}
    for name, rgb in colors.items():
        ys, xs = np.nonzero(np.all(image == rgb, axis=2))
        pending = set(zip(ys.tolist(), xs.tolist(), strict=True))
        components = 0
        while pending:
            components += 1
            stack = [pending.pop()]
            while stack:
                y, x = stack.pop()
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        adjacent = (y + dy, x + dx)
                        if adjacent in pending:
                            pending.remove(adjacent)
                            stack.append(adjacent)
        result[name] = {
            "status": "UNIQUE" if components == 1 else "MISSING" if not components else "AMBIGUOUS",
            "components": components,
            "pixels": int(xs.size),
            "uv": [float(xs.mean()), float(ys.mean())] if components == 1 else None,
        }
    return result


def _surface_colors(model):
    colors = model.geom_rgba[:, :3].copy()
    has_material = model.geom_matid >= 0
    colors[has_material] = model.mat_rgba[model.geom_matid[has_material], :3]
    return np.rint(255 * colors).astype(np.uint8)


def render_cpu(model, data, camera, spheres, background):
    """Cast a metric ray through every pixel; return a flat-color RGB rendering.

    In the SO-101 model, group 2 holds render meshes and group 0 contains the
    table. Groups 3–4 are collision proxies. Each synthetic marker or blocker is
    an opaque world-space sphere (centre in metres, radius in metres, RGB).
    """
    width, height = camera.size
    v, u = np.indices((height, width))
    x = (u - camera.principal[0]) / camera.focal[0]
    y = (v - camera.principal[1]) / camera.focal[1]
    directions = np.stack((x, y, np.ones_like(x)), axis=-1).reshape(-1, 3)
    directions = np.einsum("nj,jk->nk", directions, camera.world_to_camera)
    directions /= np.linalg.norm(directions, axis=1, keepdims=True)
    count = len(directions)
    groups = np.array([1, 0, 1, 0, 0, 0], dtype=np.uint8)
    geom = np.full(count, -1, dtype=np.int32)
    depth = np.full(count, -1.0)
    mujoco.mj_multiRay(
        model,
        data,
        camera.center,
        directions.ravel(),
        groups,
        True,
        -1,
        geom,
        depth,
        None,
        count,
        math.inf,
    )
    hit = geom >= 0
    rgb = np.empty((count, 3), dtype=np.uint8)
    rgb[:] = _color(background)
    rgb[hit] = _surface_colors(model)[geom[hit]]
    depth[~hit] = math.inf
    for center, radius, color in spheres:
        c = np.asarray(center, dtype=float)
        if c.shape != (3,) or not np.isfinite(c).all() or not math.isfinite(radius) or radius <= 0:
            raise ValueError("each sphere needs a finite world centre and positive metric radius")
        rgb_key = _color(color)
        delta = c - camera.center
        along = np.einsum("nj,j->n", directions, delta)
        discriminant = radius**2 - (delta @ delta - along**2)
        half_chord = np.sqrt(np.maximum(discriminant, 0))
        entry = along - half_chord
        distance = np.where(entry >= 0, entry, along + half_chord)
        front = (discriminant >= 0) & (distance >= 0) & (distance < depth)
        rgb[front] = rgb_key
        depth[front] = distance[front]
    return rgb.reshape(height, width, 3)
