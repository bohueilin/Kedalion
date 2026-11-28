"""Read anonymous lossless dial images and witness a bounded angle in image coordinates."""

import base64
import json
import math
import struct
import sys
import zlib
from hashlib import sha256

import numpy as np

from kedalion.sim.marker_raster import detect_markers

WIDTH, HEIGHT = 160, 120  # Existing blinded RGB study's synthetic image dimensions.
TOLERANCE_DEG = 15  # Design 3.14 and appendix Table 7d, angular component of seating.
LEGEND = {"center": (44, 182, 114), "fixture": (28, 172, 226), "object": (236, 58, 156)}
SIGNATURE = b"\x89PNG\r\n\x1a\n"
HEADER = struct.pack(">2I5B", WIDTH, HEIGHT, 8, 2, 0, 0, 0)


def _chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


def png_bytes(image):
    """Write the study's fixed unfiltered RGB8 PNG encoding with no ancillary metadata."""
    if image.shape != (HEIGHT, WIDTH, 3) or image.dtype != np.uint8:
        raise ValueError("expected a 160 by 120 RGB8 image")
    rows = b"".join(b"\0" + line.tobytes() for line in image)
    return (
        SIGNATURE
        + _chunk(b"IHDR", HEADER)
        + _chunk(b"IDAT", zlib.compress(rows))
        + _chunk(b"IEND", b"")
    )


def read_png(raw):
    if not raw.startswith(SIGNATURE):
        raise ValueError("invalid PNG signature")
    i = len(SIGNATURE)
    chunks = []
    for tag in (b"IHDR", b"IDAT", b"IEND"):
        if i + 12 > len(raw):
            raise ValueError("incomplete PNG chunk")
        n = int.from_bytes(raw[i : i + 4], "big")
        end = i + 8 + n
        if (
            end + 4 > len(raw)
            or raw[i + 4 : i + 8] != tag
            or zlib.crc32(raw[i + 4 : end]) != int.from_bytes(raw[end : end + 4], "big")
        ):
            raise ValueError("wrong PNG chunk or checksum")
        chunks.append(raw[i + 8 : end])
        i = end + 4
    if chunks[0] != HEADER or chunks[-1] or i != len(raw):
        raise ValueError("unsupported PNG encoding")
    size = HEIGHT * (1 + WIDTH * 3)
    decoder = zlib.decompressobj()
    pixels = decoder.decompress(chunks[1], size + 1)
    if len(pixels) != size or not decoder.eof or decoder.unused_data:
        raise ValueError("invalid PNG payload")
    rows = np.frombuffer(pixels, dtype=np.uint8).reshape(HEIGHT, -1)
    if rows[:, 0].any():
        raise ValueError("unsupported PNG filter")
    return rows[:, 1:].reshape(HEIGHT, WIDTH, 3)


def _wrap(angle):
    return (angle + 180) % 360 - 180


def _angle_box(center, tip):
    x, y = tip[0] - center[0], center[1] - tip[1]
    if abs(x) <= 1 and abs(y) <= 1:
        return None
    mid = math.degrees(math.atan2(y, x))
    # Rounded center and tip can each contribute half a pixel per coordinate.
    offsets = [
        _wrap(math.degrees(math.atan2(y + v, x + u)) - mid) for u in (-1, 1) for v in (-1, 1)
    ]
    return mid, min(offsets), max(offsets)


def measure_angle(center, fixture, obj):
    f, o = _angle_box(center, fixture), _angle_box(center, obj)
    if f is None or o is None:
        return {"status": "INDETERMINATE_GEOMETRY"}
    theta = _wrap(o[0] - f[0])
    lo = o[1] - f[2]
    hi = o[2] - f[1]
    t = TOLERANCE_DEG
    # Compare the unwrapped uncertainty interval with neighboring copies of the same sector.
    low, high = theta + lo, theta + hi
    if any(-t + k <= low and high <= t + k for k in (-360, 0, 360)):
        status = "INSIDE"
    elif any(low <= t + k and high >= -t + k for k in (-360, 0, 360)):
        status = "INDETERMINATE"
    else:
        status = "OUTSIDE"
    return {"status": status, "angle_deg": theta, "offset_min_deg": lo, "offset_max_deg": hi}


def decode_png(raw):
    markers = detect_markers(read_png(raw), LEGEND)
    statuses = {m["status"] for m in markers.values()}
    if statuses == {"UNIQUE"}:
        data = measure_angle(*(markers[k]["uv"] for k in ("center", "fixture", "object")))
    else:
        data = {"status": "AMBIGUOUS" if "AMBIGUOUS" in statuses else "MISSING"}
    return {"png_sha256": sha256(raw).hexdigest(), "markers": markers, **data}


def visible_bracket(times, angles):
    if (
        len(times) != len(angles)
        or not times
        or any(type(t) is not int for t in times)
        or any(b <= a for a, b in zip(times[:-1], times[1:], strict=True))
    ):
        return "TIMING_UNAVAILABLE"
    if any(m["status"] not in ("INSIDE", "OUTSIDE", "INDETERMINATE") for m in angles):
        return "ANGLE_UNAVAILABLE"
    negative = False
    for m in angles:
        if m["status"] != "INSIDE":
            negative = False
        elif m["angle_deg"] + m["offset_max_deg"] < 0:
            negative = True
        elif negative and m["angle_deg"] + m["offset_min_deg"] > 0:
            return "WITNESSED"
    return "NO_OBSERVED_BRACKET"


if __name__ == "__main__":
    for packet in sys.stdin.buffer:
        receipt = decode_png(base64.b64decode(packet.strip(), validate=True))
        print(json.dumps(receipt, sort_keys=True, allow_nan=False))
