"""Pixel-only request frames and synthetic marker interventions for free-space control."""

import hashlib
import json
import struct
import sys

import numpy as np

from kedalion.sim.marker_raster import detect_markers

SHAPE = struct.Struct(">II")
NAMES = ("donor", "receiver")


def encode_frame(image):
    """A request consists only of height, width, and lossless RGB24 bytes."""
    if (
        not isinstance(image, np.ndarray)
        or image.dtype != np.uint8
        or image.ndim != 3
        or image.shape[-1] != 3
        or not all(image.shape)
    ):
        raise ValueError("expected a nonempty RGB24 frame")
    return SHAPE.pack(*image.shape[:2]) + image.tobytes()


def serve(source, sink, legend):
    """Read independent anonymous frames until EOF; write one JSON line per request."""
    if set(legend) != set(NAMES):
        raise ValueError("expected a donor and a receiver colour")
    while header := source.read(SHAPE.size):
        if len(header) != SHAPE.size:
            raise ValueError("incomplete frame header")
        h, w = SHAPE.unpack(header)
        if not h or not w:
            raise ValueError("empty frame")
        payload = source.read(h * w * 3)
        if len(payload) != h * w * 3:
            raise ValueError("incomplete frame payload")
        image = np.frombuffer(payload, np.uint8).reshape(h, w, 3)
        receipt = {
            "frame_sha256": hashlib.sha256(header + payload).hexdigest(),
            "markers": detect_markers(image, legend),
        }
        sink.write(json.dumps(receipt, separators=(",", ":")).encode() + b"\n")
        sink.flush()


def named_pixels(frame, receipt):
    """Bind detections to the submitted view. Missing or ambiguous pixels stay missing."""
    if receipt["frame_sha256"] != hashlib.sha256(frame).hexdigest():
        raise ValueError("detection belongs to a different frame")
    uv = np.full((2, 2), np.nan)
    for i, name in enumerate(NAMES):
        marker = receipt["markers"][name]
        if marker["status"] == "UNIQUE":
            value = np.asarray(marker["uv"], dtype=float)
            if value.shape != (2,) or not np.isfinite(value).all():
                raise ValueError("unique marker needs a finite centroid")
            uv[i] = value
    return uv


def scene_markers(condition, tick, view, points, camera_center, radius, palette):
    """Construct the synthetic scene before rendering; only its pixels go to the detector."""
    donor, receiver = points
    markers = [(donor, radius, palette["donor"]), (receiver, radius, palette["receiver"])]
    if condition not in {"clean", "absent", "one_sided", "duplicate", "impostor"}:
        raise ValueError("unknown raster condition")
    if 8 <= tick <= 15:  # Frozen synthetic RGB challenge intervention.
        if condition in {"absent", "impostor"}:
            markers.pop(0)
        if condition in {"duplicate", "impostor"}:
            markers.append((donor + [0.035, 0, 0], radius, palette["donor"]))
        if condition == "one_sided" and view == 1:
            markers.append(((camera_center + donor) / 2, 2 * radius, palette["occluder"]))
    return markers


if __name__ == "__main__":
    serve(sys.stdin.buffer, sys.stdout.buffer, json.loads(sys.argv[1]))
