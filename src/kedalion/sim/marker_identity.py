"""Matched-image marker decoding and a separate per-pixel identity scorer."""

import numpy as np

from kedalion.sim.marker_raster import detect_markers


def decode(image, palette):
    """Process one anonymous RGB view with three fixed rules using a static two-color legend."""
    if set(palette) != {"magenta", "amber"}:
        raise ValueError("expected the two declared marker colors")
    colors = detect_markers(image, palette)
    pooled = image.copy()
    pooled[np.all(image == palette["amber"], axis=2)] = palette["magenta"]
    union = detect_markers(pooled, {"union": palette["magenta"]})["union"]

    def decision(found, selected):
        return {
            "status": "ACCEPTED" if found["status"] == "UNIQUE" else found["status"],
            "uv": found["uv"],
            "selected": selected,
            "components": found["components"],
        }

    legend = decision(colors["magenta"], "magenta")
    both = legend.copy()
    if colors["amber"]["status"] != "UNIQUE":
        both.update(status=f"SECOND_CODE_{colors['amber']['status']}", uv=None)
    return {"pooled": decision(union, "union"), "legend": legend, "both_codes": both}


def source_role(image, truth_image, palette, truth_palette, decision):
    """Reveal the scene identities underlying every pixel in an accepted component."""
    if decision["status"] != "ACCEPTED":
        return None
    if image.shape != truth_image.shape or set(truth_palette) != {"A", "B"}:
        raise ValueError("source labels must match the observation shape and both objects")
    mask = np.all(image == palette["magenta"], axis=2)
    if decision["selected"] == "union":
        mask |= np.all(image == palette["amber"], axis=2)
    elif decision["selected"] != "magenta":
        raise ValueError("unknown selection")
    selected = truth_image[mask]
    if not len(selected):
        raise ValueError("empty accepted component")
    present = []
    identified = np.zeros(len(selected), dtype=bool)
    for role, rgb in truth_palette.items():
        match = np.all(selected == rgb, axis=1)
        if match.any():
            present.append(role)
            identified |= match
    if not identified.all():
        raise ValueError("selected pixel has an unknown source")
    return present[0] if len(present) == 1 else "mixed"


def disposition(target, roles, reconstructed):
    """Score every attempted stereo decision, including missing and impure selections."""
    if target not in {"A", "B"} or len(roles) != 2:
        raise ValueError("expected one task role and two view selections")
    if not reconstructed or None in roles:
        return "abstained"
    if "mixed" in roles:
        return "mixed"
    if roles[0] != roles[1]:
        return "cross_view"
    return "correct" if roles[0] == target else "wrong_object"
