"""The synthetic pixel boundary receives one anonymous view and returns its own identity."""

import hashlib
import io
import json
import struct

import numpy as np
import pytest

COLORS = {"donor": [244, 37, 201], "receiver": [12, 233, 219]}


def test_worker_input_contains_only_shape_and_uncompressed_rgb_pixels():
    from kedalion.sim import blind_rgb_feedback as optical

    image = np.zeros((5, 8, 3), np.uint8)
    image[1, 2] = COLORS["donor"]
    image[2, 3] = COLORS["donor"]
    image[4, 6] = COLORS["receiver"]
    frame = optical.encode_frame(image)
    assert frame == struct.pack(">II", 5, 8) + image.tobytes()
    out = io.BytesIO()
    optical.serve(io.BytesIO(frame), out, COLORS)
    receipt = json.loads(out.getvalue())
    assert set(receipt) == {"frame_sha256", "markers"}
    assert receipt["frame_sha256"] == hashlib.sha256(frame).hexdigest()
    assert receipt["markers"]["donor"] == {
        "components": 1,
        "pixels": 2,
        "status": "UNIQUE",
        "uv": [2.5, 1.5],
    }
    np.testing.assert_array_equal(optical.named_pixels(frame, receipt), [[2.5, 1.5], [6, 4]])


def test_missing_ambiguous_and_valid_views_have_separate_receipts():
    from kedalion.sim import blind_rgb_feedback as optical

    image = np.zeros((4, 8, 3), np.uint8)
    image[1, 1] = image[1, 6] = COLORS["donor"]
    first = optical.encode_frame(image)
    image[2, 3] = COLORS["receiver"]
    second = optical.encode_frame(image)
    sink = io.BytesIO()
    optical.serve(io.BytesIO(first + second), sink, COLORS)
    a, b = map(json.loads, sink.getvalue().splitlines())
    assert a["markers"]["donor"]["status"] == "AMBIGUOUS"
    assert a["markers"]["receiver"]["status"] == "MISSING"
    assert np.isnan(optical.named_pixels(first, a)).all()
    assert np.isnan(optical.named_pixels(second, b)[0]).all()
    np.testing.assert_array_equal(optical.named_pixels(second, b)[1], [3, 2])
    with pytest.raises(ValueError, match="different frame"):
        optical.named_pixels(second, a)


@pytest.mark.parametrize(
    "wire", [b"x", struct.pack(">II", 2, 3) + b"short", struct.pack(">II", 0, 3)]
)
def test_worker_rejects_partial_or_empty_frame(wire):
    from kedalion.sim import blind_rgb_feedback as optical

    with pytest.raises(ValueError, match="frame"):
        optical.serve(io.BytesIO(wire), io.BytesIO(), COLORS)


def test_threshold_free_impostor_can_be_the_only_identifiable_colour():
    from kedalion.sim import blind_rgb_feedback as optical

    p = np.array([[0.2, 0.01, 0.15], [0.1, -0.4, 0.19]])
    palette = {**COLORS, "occluder": [60, 68, 76]}

    def scene(condition, tick=8, view=1):
        return optical.scene_markers(condition, tick, view, p, np.ones(3), 0.012, palette)

    for condition in ["absent", "one_sided", "duplicate", "impostor"]:
        for tick in (0, 7, 16):
            plain = scene(condition, tick)
            np.testing.assert_array_equal(plain[0][0], p[0])
            assert len(plain) == 2
    assert len(scene("one_sided", view=0)) == 2
    assert len(scene("one_sided")) == 3
    blocked = scene("one_sided")[-1]
    np.testing.assert_allclose(blocked[0], (np.ones(3) + p[0]) / 2)
    assert blocked[1:] == (0.024, palette["occluder"])
    assert [entry[2] for entry in scene("absent")] == [COLORS["receiver"]]
    duplicate = scene("duplicate")
    assert sum(entry[2] == COLORS["donor"] for entry in duplicate) == 2
    impostor = scene("impostor")
    donor = [c for c, _, rgb in impostor if rgb == COLORS["donor"]]
    assert len(donor) == 1
    np.testing.assert_allclose(donor[0], p[0] + [0.035, 0, 0])
