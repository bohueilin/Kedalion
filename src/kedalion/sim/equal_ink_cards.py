"""Matched-area synthetic cards for the follow/mirror first-decision experiment."""

from numbers import Integral

import numpy as np


def card_family(group, direction, *, held_out):
    """Choose a paired, task-independent pose, appearance and shuffle seed."""
    if not isinstance(group, Integral) or group < 0 or direction not in (-1, 1):
        raise ValueError("expected a nonnegative original group and signed direction")
    rng = np.random.default_rng(165023 + 2 * int(group) + int(direction == 1))
    colors = ((235, 41), (20, 171)) if held_out else ((32, 196), (200, 68))
    background, foreground = colors[int(rng.integers(2))]
    return {
        "center_x": int(rng.integers(16, 49)),
        "center_y": int(rng.integers(16, 33)),
        "length": int(rng.choice((10, 14, 18) if held_out else (8, 12, 16))),
        "thickness": int(rng.choice((2, 3))),
        "gap": int(rng.choice((2, 6) if held_out else (4, 8))),
        "vertical": bool(rng.integers(2)),
        "background": background,
        "foreground": foreground,
        "scramble_seed": int(rng.integers(0, 2**32)),
    }


def render_card(
    task,
    treatment,
    *,
    center_x,
    center_y,
    length,
    thickness,
    gap,
    vertical,
    background,
    foreground,
    scramble_seed,
):
    """Return lossless 64×48 PGM bytes. Both tasks have equal area and centroid."""
    if task not in (-1, 1) or treatment not in ("clean", "blank", "swap", "scramble"):
        raise ValueError("unknown task or card intervention")
    dims = (center_x, center_y, length, thickness, gap, background, foreground, scramble_seed)
    if not all(isinstance(value, Integral) for value in dims):
        raise ValueError("card coordinates, intensities and shuffle seed must be integers")
    if (
        length <= 0
        or thickness <= 0
        or gap <= 0
        or length % 2
        or gap % 2
        or not 0 <= background <= 255
        or not 0 <= foreground <= 255
        or foreground == background
        or scramble_seed < 0
    ):
        raise ValueError("invalid card size, colors or shuffle seed")
    image = np.full((48, 64), background, dtype=np.uint8)
    canvas = image.T if vertical else image
    cx, cy = (center_y, center_x) if vertical else (center_x, center_y)
    start = cx - length // 2
    row = cy - thickness // 2
    if (
        start - gap // 2 < 1
        or start + length + gap // 2 >= canvas.shape[1]
        or row < 1
        or row + thickness >= canvas.shape[0]
    ):
        raise ValueError("card must remain inside its complete background border")
    if treatment == "scramble":
        # A common permutation for both tasks preserves their histogram without providing a sign.
        rng = np.random.default_rng(scramble_seed)
        locations = rng.choice(46 * 62, size=length * thickness, replace=False)
        image[1 + locations // 62, 1 + locations % 62] = foreground
    elif treatment != "blank":
        shown = -task if treatment == "swap" else task
        rows = slice(row, row + thickness)
        if shown == 1:
            canvas[rows, start : start + length] = foreground
        else:
            span = length // 2
            left, right = start - gap // 2, cx + gap // 2
            canvas[rows, left : left + span] = foreground
            canvas[rows, right : right + span] = foreground
    return b"P5\n64 48\n255\n" + image.tobytes()
