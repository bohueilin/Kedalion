"""Select the exact pixel frames available on a simulated exposure/arrival timeline."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class FrameStamp:
    frame_id: str
    capture_h: int | None
    arrival_h: int
    matched: bool | None


def _trusted(stamps):
    first = {}
    times = {}
    for stamp in stamps:
        if type(stamp.arrival_h) is not int or stamp.arrival_h < 0:
            raise ValueError("expected nonnegative integer arrival time")
        if stamp.matched is not True or stamp.capture_h is None:
            continue
        if type(stamp.capture_h) is not int or not 0 <= stamp.capture_h <= stamp.arrival_h:
            raise ValueError("exposure must be a nonnegative integer at or before arrival")
        if not isinstance(stamp.frame_id, str) or not stamp.frame_id:
            raise ValueError("each matched capture needs a stable frame identity")
        prior = first.setdefault(stamp.frame_id, stamp)
        if (
            prior.capture_h != stamp.capture_h
            or times.setdefault(stamp.capture_h, stamp.frame_id) != stamp.frame_id
        ):
            raise ValueError("inconsistent frame identity or capture time")
    return first


def support(stamps, target_h: int, mode: str) -> dict:
    """Describe the timestamped support for one query. Times are synthetic half-ticks.

    Online modes inspect only receipts already delivered. The retrospective variant
    may use later captures or later arrivals; each accepted estimate lists both.
    """
    if type(target_h) is not int or target_h < 0:
        raise ValueError("expected a nonnegative query time")
    if mode not in ("online_latest", "online_linear", "retrospective_linear"):
        raise ValueError("unknown pixel alignment method")
    post = mode == "retrospective_linear"
    considered = [s for s in stamps if post or s.arrival_h <= target_h]
    if any(a.arrival_h > b.arrival_h for a, b in zip(considered, considered[1:], strict=False)):
        raise ValueError("camera receipts must be in nondecreasing arrival order")
    first = _trusted(considered)
    result = {
        "status": "AVAILABLE",
        "ids": [],
        "capture_h": [],
        "arrival_h": [],
        "weights": [],
        "lookahead_h": None,
        "newest_capture_age_h": None,
        "republished": False,
    }
    if post:
        earlier = [s for s in first.values() if s.capture_h <= target_h]
        later = [s for s in first.values() if s.capture_h >= target_h]
        if not earlier or not later:
            return result | {"status": "NO_BRACKET"}
        a = max(earlier, key=lambda s: s.capture_h)
        b = min(later, key=lambda s: s.capture_h)
        selected = [a] if a is b else [a, b]
    else:
        if not considered:
            return result | {"status": "NO_ARRIVAL"}
        latest = considered[-1]
        if latest.matched is not True:
            return result | {"status": "UNMATCHED_RETURN"}
        if latest.capture_h is None:
            return result | {"status": "UNKNOWN_EXPOSURE"}
        result["republished"] = latest is not first[latest.frame_id]
        selected = [latest]
        if mode == "online_linear" and latest.capture_h != target_h:
            if any(s.capture_h > latest.capture_h for s in first.values()):
                return result | {"status": "OUT_OF_ORDER_CAPTURE"}
            earlier = [s for s in first.values() if s.capture_h < latest.capture_h]
            if not earlier:
                return result | {"status": "NEED_PREVIOUS"}
            selected.insert(0, max(earlier, key=lambda s: s.capture_h))
    weights = [1.0]
    if len(selected) == 2:
        left, right = selected
        fraction = (target_h - left.capture_h) / (right.capture_h - left.capture_h)
        weights = [1 - fraction, fraction]
    return result | {
        "ids": [s.frame_id for s in selected],
        "capture_h": [s.capture_h for s in selected],
        "arrival_h": [s.arrival_h for s in selected],
        "weights": weights,
        "lookahead_h": max(0, max(s.arrival_h for s in selected) - target_h),
        "newest_capture_age_h": target_h - max(s.capture_h for s in selected),
    }


def apply_support(record, pixels_by_id):
    """Apply the selected time weights to the named pixels without reading other frames."""
    if record["status"] != "AVAILABLE" or not record["ids"]:
        raise ValueError("no verified pixel support")
    vectors = [np.asarray(pixels_by_id[i], dtype=float) for i in record["ids"]]
    if any(v.shape != vectors[0].shape or not np.isfinite(v).all() for v in vectors):
        raise ValueError("expected equal finite pixel arrays")
    return sum(w * v for w, v in zip(record["weights"], vectors, strict=True))
