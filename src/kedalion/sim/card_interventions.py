"""Render the simulated card observations used to evaluate command abstention."""

import numpy as np

from kedalion.sim.equal_ink_cards import card_family, render_card


def make_card(group, direction, task, family):
    """Return a lossless pixel image or None for an explicitly missing observation."""
    params = card_family(group, direction, held_out=True)
    if task not in (-1, 1):
        raise ValueError("expected follow or mirror task")
    if family == "missing":
        return None

    source_task = task
    treatment = "clean"
    if family in ("clean", "swap", "blank", "scramble"):
        treatment = family
    elif family == "style":
        params.update(
            center_x=params["center_x"] + 2,
            center_y=params["center_y"] - 2,
            vertical=not params["vertical"],
            background=255 - params["background"],
            foreground=255 - params["foreground"],
        )
    elif family == "off_axis":
        source_task = -1
    elif family not in ("notch", "multitone"):
        raise ValueError("unknown card observation family")

    encoded = render_card(source_task, treatment, **params)
    pixels = np.frombuffer(encoded.split(b"\n", 3)[3], np.uint8).reshape(48, 64).copy()
    canvas = pixels.T if params["vertical"] else pixels
    if family == "off_axis":
        center = params["center_y"] if params["vertical"] else params["center_x"]
        canvas[:, center:] = np.roll(canvas[:, center:], 1, axis=0)
    elif family in ("notch", "multitone"):
        row, col = np.argwhere(canvas != params["background"])[0]
        level = params["background"]
        if family == "multitone":
            level = (level + params["foreground"]) // 2
        canvas[row, col + 1] = level
    return pixels
