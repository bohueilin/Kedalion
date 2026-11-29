"""Visible follow/mirror task codes for a paired, simulator-only decision experiment."""

import numpy as np

_PGM = b"P5\n64 48\n255\n"


def render_cue(task, family, origin):
    """Encode one task at a declared nuisance placement in a lossless grayscale crop."""
    if task not in (-1, 0, 1) or family not in ("vertical", "horizontal"):
        raise ValueError("unknown task cue or nuisance family")
    x, y = origin
    if not (
        isinstance(x, (int, np.integer))
        and isinstance(y, (int, np.integer))
        and 0 < x < 45
        and 0 < y < 30
    ):
        raise ValueError("cue origin must leave a complete background border")
    vertical = family == "vertical"
    bg, fg = (32, 192) if vertical else (224, 64)
    image = np.full((48, 64), bg, np.uint8)
    for i in range({1: 1, -1: 2, 0: 0}[task]):
        if vertical:
            image[y : y + 12, x + 7 * i : x + 7 * i + 2] = fg
        else:
            image[y + 7 * i : y + 7 * i + 3, x : x + 12] = fg
    return _PGM + image.tobytes()


def read_cue(pgm):
    """Decode the pixels alone, abstaining if the visible component count has no task."""
    if not isinstance(pgm, bytes) or not pgm.startswith(_PGM) or len(pgm) != len(_PGM) + 64 * 48:
        raise ValueError("expected a complete registered PGM cue crop")
    a = np.frombuffer(pgm[len(_PGM) :], np.uint8).reshape(48, 64)
    if not all(np.all(edge == a[0, 0]) for edge in (a[0], a[-1], a[:, 0], a[:, -1])):
        return None
    pixels = set(zip(*np.nonzero(a != a[0, 0]), strict=True))
    count = 0
    while pixels:
        count += 1
        if count > 2:
            return None
        frontier = [pixels.pop()]
        while frontier:
            y, x = frontier.pop()
            for other in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if other in pixels:
                    pixels.remove(other)
                    frontier.append(other)
    return {1: 1, 2: -1}.get(count)


def task_actions(follow_increment_rad, receiver_rad, ranges_rad):
    """Return opposite three-axis targets in degrees and the paired state-only MAE floor."""
    step, receiver, ranges = map(np.asarray, (follow_increment_rad, receiver_rad, ranges_rad))
    if (
        step.shape != (3,)
        or receiver.shape != (3,)
        or ranges.shape != (3, 2)
        or not all(np.isfinite(v).all() for v in (step, receiver, ranges))
    ):
        raise ValueError("expected finite three-joint inputs")
    targets = np.stack((receiver + step, receiver - step))
    if np.any(targets < ranges[:, 0]) or np.any(targets > ranges[:, 1]):
        raise ValueError("one task target falls outside a model joint range")
    plus = np.rad2deg(step)
    return plus, -plus, float(np.mean(np.abs(plus)))
