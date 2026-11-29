"""Apply an exact lossless card grammar to proposals in the simulated follow/mirror task."""

import numpy as np


def classify_card(image):
    """Classify a complete two-tone glyph. None denotes a missing observation."""
    if image is None:
        return "missing"
    pixels = np.asarray(image)
    if pixels.shape != (48, 64) or pixels.dtype != np.uint8:
        raise ValueError("expected one 48 by 64 uint8 image or None")

    foreground = pixels != pixels[0, 0]
    rows, cols = np.nonzero(foreground)
    if not rows.size:
        return "blank"
    y0, y1, x0, x1 = rows.min(), rows.max(), cols.min(), cols.max()
    if y0 == 0 or x0 == 0 or y1 == pixels.shape[0] - 1 or x1 == pixels.shape[1] - 1:
        return "malformed"
    if np.any(pixels[rows, cols] != pixels[rows[0], cols[0]]):
        return "malformed"

    glyph = foreground[y0 : y1 + 1, x0 : x1 + 1]
    if glyph.shape[0] == glyph.shape[1]:
        return "malformed"
    if glyph.shape[0] > glyph.shape[1]:
        glyph = glyph.T

    # Across its thickness, a bar or pair of bars has exactly the same scanline.
    line = glyph[0]
    if not np.all(glyph == line):
        return "malformed"
    gap = np.flatnonzero(~line)
    if not len(gap):
        return "follow" if len(line) % 2 == 0 else "malformed"
    contiguous = gap[-1] - gap[0] + 1 == len(gap)
    equal_lengths = gap[0] == len(line) - gap[-1] - 1
    if contiguous and equal_lengths and len(gap) % 2 == 0:
        return "mirror"
    return "malformed"


def apply_card_decisions(decisions, raw_deg):
    """Copy admitted actions and issue zero for declined rows, preserving the raw proposals.

    A missing image has no model output and uses three NaNs in this input table.
    Every present image retains a finite raw prediction, including declined images.
    """
    labels = np.asarray(decisions)
    raw = np.asarray(raw_deg)
    if labels.ndim != 1 or raw.shape != (len(labels), 3) or raw.dtype.kind not in "fiu":
        raise ValueError("expected one decision and three numeric motor increments per row")
    if not np.isin(labels, ("follow", "mirror", "blank", "malformed", "missing")).all():
        raise ValueError("unknown card decision")
    missing = labels == "missing"
    if not np.isnan(raw[missing]).all() or not np.isfinite(raw[~missing]).all():
        raise ValueError("only missing cards have absent raw increments (three NaNs)")
    accepted = np.isin(labels, ("follow", "mirror"))
    issued = np.zeros_like(raw, dtype=float)
    issued[accepted] = raw[accepted]
    return issued
