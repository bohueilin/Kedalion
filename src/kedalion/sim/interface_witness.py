"""Read a separately registered plate and article in anonymous synthetic PNG observations."""

import base64
import json
import sys
from hashlib import sha256

import numpy as np

from kedalion.sim.dock_pixels import LEGEND, measure_angle, read_png

ANCHORS = tuple((100 + i, 50, 210) for i in range(4))
FINISHES = {"gold": (190, 150, 40), "gray": (150, 150, 150)}
DOT = np.ones((3, 3), dtype=bool)
_Y, _X = np.ogrid[-7:8, -7:8]
COLLAR = (25 <= _X**2 + _Y**2) & (_X**2 + _Y**2 <= 49)


def _centers(image, color, template):
    mask = image[:, :, 0] == color[0]
    mask[mask] = (image[mask] == color).all(axis=1)
    ys, xs = np.nonzero(mask)
    pending = set(zip(xs.tolist(), ys.tolist(), strict=True))
    centers = []
    while pending:
        component = [pending.pop()]
        for x, y in component:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    neighbor = (x + dx, y + dy)
                    if neighbor in pending:
                        pending.remove(neighbor)
                        component.append(neighbor)
        horizontal, vertical = zip(*component, strict=True)
        left, right = min(horizontal), max(horizontal)
        top, bottom = min(vertical), max(vertical)
        if np.array_equal(mask[top : bottom + 1, left : right + 1], template):
            centers.append(((left + right) // 2, (top + bottom) // 2))
    return centers


def _only(values):
    return values[0] if len(values) == 1 else None


def _registered(anchors, collars):
    if None in anchors:
        return None, "DATUM_MISSING"
    a, b, c, d = np.array(anchors, dtype=float)
    if max(abs(a + d - b - c)) > 2:
        return None, "DATUM_INCONSISTENT"
    horizontal, vertical = b - a, c - a
    area = horizontal[0] * vertical[1] - horizontal[1] * vertical[0]
    # Each observed edge coordinate has at most one pixel of rounding error.
    area_error = abs(horizontal).sum() + abs(vertical).sum() + 2
    if abs(area) <= area_error:
        return None, "DATUM_DEGENERATE"
    sites = []
    for fraction in (0.25, 0.75):
        expected = ((a + c) * (1 - fraction) + (b + d) * fraction) / 2
        site = _only([point for point, _ in collars if max(abs(expected - point)) <= 1])
        sites.append(site)
    if len(collars) != 2 or None in sites or sites[0] == sites[1]:
        return None, "APERTURES_UNREGISTERED"
    return sites, "REGISTERED"


def read_top(raw):
    """Locate the marked article or reference selector relative to visible plate geometry."""
    image = read_png(raw)
    anchors = [_only(_centers(image, color, DOT)) for color in ANCHORS]
    collars = [
        (p, finish) for finish, rgb in FINISHES.items() for p in _centers(image, rgb, COLLAR)
    ]
    axis = _only(_centers(image, LEGEND["center"], DOT))
    seen = _only([f for point, f in collars if point == axis])
    sites, state = _registered(anchors, collars)
    site = None
    if sites:
        if axis in sites:
            site = sites.index(axis)
        else:
            state = "AXIS_MISSING" if axis is None else "AXIS_OFF_APERTURE"
    angle = {"status": "UNAVAILABLE"}
    tip = _only(_centers(image, LEGEND["object"], DOT))
    if axis is not None and seen is not None and tip is not None:
        guides = _centers(image, LEGEND["fixture"], DOT)
        distances = [(sum((p - q) ** 2 for p, q in zip(g, axis, strict=True)), g) for g in guides]
        if distances:
            closest = min(d for d, _ in distances)
            guide = _only([g for d, g in distances if d == closest])
            if guide is not None:
                angle = measure_angle(axis, guide, tip)
    return {"site": site, "state": state, "finish": seen, "angle": angle}


def read_side(raw):
    """Observe height from two independent rounded vertical coordinates in the side image."""
    image = read_png(raw)
    datum = _only(_centers(image, LEGEND["fixture"], DOT))
    article = _only(_centers(image, LEGEND["center"], DOT))
    if datum is None or article is None:
        return {"height_px": None, "interval_px": None}
    height = datum[1] - article[1]
    return {"height_px": height, "interval_px": [height - 1, height + 1]}


def compare(reference, episode):
    identity = "ABSTAIN"
    if reference["site"] is not None and episode["site"] is not None:
        identity = "TARGET" if reference["site"] == episode["site"] else "OTHER"
    local = "ABSTAIN"
    if reference["finish"] is not None and episode["finish"] is not None:
        local = "MATCH" if reference["finish"] == episode["finish"] else "DIFFERENT"
    return {
        "identity": identity,
        "local_finish": local,
        "reference_status": reference["state"],
        "episode_status": episode["state"],
        "angle": episode["angle"],
        "mechanical_engagement": "UNOBSERVED",
        "retention": "UNOBSERVED",
    }


def main():
    for line in sys.stdin.buffer:
        role, encoded = line.split()
        if role not in (b"top", b"side"):
            raise ValueError("unknown optical view")
        raw = base64.b64decode(encoded, validate=True)
        observation = (read_top if role == b"top" else read_side)(raw)
        print(json.dumps([role.decode(), sha256(raw).hexdigest(), observation], sort_keys=True))


if __name__ == "__main__":
    main()
