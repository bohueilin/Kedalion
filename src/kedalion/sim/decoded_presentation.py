"""Exact visual presentation descriptors for a registered set of silent synthetic movies."""

from __future__ import annotations

import re
from fractions import Fraction

_COLOR = ("color_range", "color_space", "color_primaries", "color_transfer", "chroma_location")
_LAYOUT = (
    "width",
    "height",
    "sample_aspect_ratio",
    "display_aspect_ratio",
    "pix_fmt",
    "field_order",
)
_FRAME_LAYOUT = ("width", "height", "sample_aspect_ratio", "pix_fmt")
_COMPONENTS = ("rgb24_frames", "timeline", "declarations")


def _excluded(reason):
    return {"status": "EXCLUDED", "reason": reason}


def describe(probe, rgb24_frames):
    """Describe all screens in one eligible exported clip under a single software decoder."""
    streams, fmt = probe["streams"], probe["format"]
    if len(streams) != 1 or fmt.get("nb_streams") != 1 or streams[0].get("codec_type") != "video":
        return _excluded("extra_streams")
    if probe.get("chapters"):
        return _excluded("chapters")
    if fmt.get("nb_stream_groups", 0) or fmt.get("nb_programs", 0):
        return _excluded("stream_groups")
    stream = streams[0]
    if set(fmt.get("tags", {})) - {
        "major_brand",
        "minor_version",
        "compatible_brands",
        "encoder",
    } or set(stream.get("tags", {})) - {"language", "handler_name", "encoder"}:
        return _excluded("presentation_tags")
    if any(v for k, v in stream.get("disposition", {}).items() if k != "default"):
        return _excluded("track_disposition")
    sides = {d.get("side_data_type") for d in stream.get("side_data_list", [])}
    if "Display Matrix" in sides:
        return _excluded("orientation")
    if sides:
        return _excluded("unsupported_side_data")
    if stream.get("field_order") != "progressive":
        return _excluded("interlaced")
    frames = probe["frames"]
    if (
        not frames
        or len(frames) != len(rgb24_frames)
        or any(not isinstance(h, str) or not re.fullmatch("[0-9a-f]{64}", h) for h in rgb24_frames)
    ):
        return _excluded("decoded_roster")
    stream_meta = {k: stream.get(k) for k in (*_LAYOUT, *_COLOR)}
    stream_meta["track_language"] = stream.get("tags", {}).get("language")
    stream_meta["handler_name"] = stream.get("tags", {}).get("handler_name")
    for frame in frames:
        if frame.get("media_type") != "video" or frame.get("stream_index") != stream.get("index"):
            return _excluded("decoded_roster")
        # These pinned x264 inputs carry unregistered encoder SEI. The study defines a
        # plain RGB screen without application overlays and checks all other side data.
        frame_sides = {d.get("side_data_type") for d in frame.get("side_data_list", [])}
        if frame_sides - {"H.26[45] User Data Unregistered SEI message"}:
            return _excluded("unsupported_side_data")
        if any(frame.get("crop_" + side, 0) for side in ("left", "right", "bottom", "top")):
            return _excluded("crop")
        if frame.get("interlaced_frame") != 0:
            return _excluded("interlaced")
        if frame.get("repeat_pict") != 0:
            return _excluded("repeated_field")
        if any(frame.get(k) != stream.get(k) for k in ("width", "height", "pix_fmt")):
            return _excluded("changing_frame_geometry")
    if any(type(stream.get(k)) is not int for k in ("start_pts", "duration_ts")) or any(
        type(f.get(k)) is not int for f in frames for k in ("pts", "duration")
    ):
        return _excluded("missing_time")
    try:
        tb = Fraction(stream["time_base"])
        container_start = Fraction(fmt["start_time"])
        container_duration = Fraction(fmt["duration"])
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return _excluded("missing_time")
    if tb <= 0 or container_duration <= 0 or any(f["duration"] <= 0 for f in frames):
        return _excluded("missing_time")
    if any(
        a["pts"] + a["duration"] != b["pts"] for a, b in zip(frames[:-1], frames[1:], strict=True)
    ):
        return _excluded("noncontiguous_timeline")
    if (
        stream["start_pts"] != frames[0]["pts"]
        or stream["start_pts"] + stream["duration_ts"] != frames[-1]["pts"] + frames[-1]["duration"]
    ):
        return _excluded("stream_extent")
    return {
        "status": "ELIGIBLE",
        "rgb24_frames": list(rgb24_frames),
        "timeline": {
            "container_start": str(container_start),
            "container_duration": str(container_duration),
            "stream_start": str(tb * stream["start_pts"]),
            "stream_duration": str(tb * stream["duration_ts"]),
            "frames": [[str(tb * f["pts"]), str(tb * f["duration"])] for f in frames],
        },
        "declarations": {
            "stream": stream_meta,
            "frames": [{k: f.get(k) for k in (*_FRAME_LAYOUT, *_COLOR)} for f in frames],
        },
    }


def compare(a, b):
    if a["status"] != "ELIGIBLE" or b["status"] != "ELIGIBLE":
        return {"status": "INELIGIBLE", "reasons": [a.get("reason"), b.get("reason")]}
    differences = [k for k in _COMPONENTS if a[k] != b[k]]
    return {
        "status": "SCOPED_DIFFERENT" if differences else "SCOPED_EQUAL",
        "differences": differences,
    }
