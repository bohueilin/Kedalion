"""Read synthetic milestone cues from observed channels for one subject at a time."""

from __future__ import annotations

import math

import numpy as np

from kedalion.sim.dock_pixels import read_png
from kedalion.sim.marker_raster import detect_markers

WITNESSED = "WITNESSED"
NO_WITNESS = "NO_WITNESS"
UNAVAILABLE = "UNAVAILABLE"
INELIGIBLE = "INELIGIBLE"
STAGES = ("grasp", "handover_accepted", "seated", "rotated_past_mark")
COLORS = {"datum": (70, 184, 232), "article": (239, 101, 62)}


def cumulative(stages):
    if len(stages) != len(STAGES) or len({subject for subject, _ in stages}) != 1:
        raise ValueError("four ordered stages must refer to a single subject")
    result = []
    seen = True
    for _, status in stages:
        if status not in (WITNESSED, NO_WITNESS, UNAVAILABLE, INELIGIBLE):
            raise ValueError("unknown stage cue status")
        seen = seen and status == WITNESSED
        result.append(seen)
    return result


def _receipt(subject, raw):
    return {"raw": raw, "cumulative": cumulative([(subject, status) for status in raw])}


def _ordered(times):
    return all(type(t) is int for t in times) and all(
        b > a for a, b in zip(times[:-1], times[1:], strict=True)
    )


def jaw_receipt(*, times, y, neither, pads, up, ballistic_px, shared):
    """Combine separate optical and pad readings in a matched withdrawal experiment."""
    n = len(times)
    if n < 4 or n % 4 or not math.isfinite(ballistic_px) or ballistic_px <= 0:
        raise ValueError("need four complete phases and a positive free-motion reference")
    k = n // 4
    p = 2 * k
    arrays = [(y, (n,)), (neither, (n,)), (pads, (n, 4)), (up, (n, 2))]
    for v, shape in arrays:
        if v is not None and (np.shape(v) != shape or not np.isfinite(v).all()):
            raise ValueError("incomplete time-aligned sensor channel")
    if y is None or pads is None or up is None or not _ordered(times):
        return _receipt(
            "sphere", [UNAVAILABLE, UNAVAILABLE if shared else INELIGIBLE, UNAVAILABLE, UNAVAILABLE]
        )
    y = np.asarray(y)
    pads, up = np.asarray(pads), np.asarray(up)
    if np.any(pads < 0):
        raise ValueError("pad normal forces must be nonnegative")
    grasp = (
        np.any((pads[:k, :2] > 0).all(axis=1))
        and up[:k, 0].sum() > 0
        and not pads[:k, 2:].any()
        and y[k - 1] - y[0] + 1 < ballistic_px
    )
    handover = INELIGIBLE
    if shared and neither is None:
        handover = UNAVAILABLE
    elif shared:
        prior = pads[k:p].reshape(k, 2, 2) > 0
        r = pads[p:]
        displacement = y[-1] - y[p - 1]
        free = neither[-1] - neither[p - 1]
        witnessed = (
            np.any(prior.any(axis=2).all(axis=1))
            and not r[:, :2].any()
            and np.any((r[:, 2:] > 0).all(axis=1))
            and up[p:, 1].sum() > 0
            and displacement + 1 < free - 1
        )
        handover = WITNESSED if witnessed else NO_WITNESS
    return _receipt(
        "sphere", [WITNESSED if grasp else NO_WITNESS, handover, UNAVAILABLE, UNAVAILABLE]
    )


def side_receipt(raw):
    markers = detect_markers(read_png(raw), COLORS)
    statuses = {m["status"] for m in markers.values()}
    if statuses != {"UNIQUE"}:
        return {"status": "AMBIGUOUS" if "AMBIGUOUS" in statuses else "MISSING"}
    h = markers["datum"]["uv"][1] - markers["article"]["uv"][1]
    return {
        "height_px_interval": [h - 1, h + 1],
        "status": "COMPATIBLE" if abs(h) <= 1 else "SEPARATE",
    }


def _seat_cue(angle, side, interface, force):
    if (
        angle["status"] == "OUTSIDE"
        or side["status"] == "SEPARATE"
        or (interface == "seat" and force == 0)
    ):
        return NO_WITNESS
    if angle["status"] == "INSIDE" and side["status"] == "COMPATIBLE" and interface == "seat":
        if force is not None and force > 0:
            return WITNESSED
    return UNAVAILABLE


def dock_receipt(times, angles, sides, pressure):
    """A positive bracket uses two ordered angular observations with contact evidence."""
    forces = pressure["forces"]
    if len(times) == 0 or len({len(a) for a in (times, angles, sides, forces)}) != 1:
        raise ValueError("unaligned dock observations")
    if any(f is not None and (not math.isfinite(f) or f < 0) for f in forces):
        raise ValueError("invalid interface pressure")
    cues = [
        _seat_cue(a, s, pressure["interface"], f)
        for a, s, f in zip(angles, sides, forces, strict=True)
    ]
    seated = WITNESSED if WITNESSED in cues else UNAVAILABLE if UNAVAILABLE in cues else NO_WITNESS
    crossing = UNAVAILABLE if UNAVAILABLE in cues or not _ordered(times) else NO_WITNESS
    if _ordered(times):
        negative = False
        for cue, a in zip(cues, angles, strict=True):
            if cue != WITNESSED:
                negative = False
            elif a["angle_deg"] + a["offset_max_deg"] < 0:
                negative = True
            elif negative and a["angle_deg"] + a["offset_min_deg"] > 0:
                crossing = WITNESSED
                break
    return _receipt("article", [UNAVAILABLE, UNAVAILABLE, seated, crossing])
