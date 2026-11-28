"""Pixel-only angle witnesses from an abstract dial, independent of physical milestone grading."""

import json
import math

import numpy as np
import pytest


def radial(degrees, radius):
    a = math.radians(degrees)
    return [80 + radius * math.cos(a), 60 - radius * math.sin(a)]


@pytest.mark.parametrize(
    "ref,obj,want",
    [
        (0, 0, "INSIDE"),
        (173, -179, "INSIDE"),
        (-173, 179, "INSIDE"),
        (0, 15, "INDETERMINATE"),
        (0, 30, "OUTSIDE"),
        (0, 180, "OUTSIDE"),
    ],
)
def test_quantized_circular_angle_witness(ref, obj, want):
    from kedalion.sim.dock_pixels import measure_angle

    c = [80, 60]
    f = np.rint(radial(ref, 30))
    o = np.rint(radial(obj, 40))
    result = measure_angle(c, f, o)
    assert result["status"] == want
    diff = (obj - ref - result["angle_deg"] + 180) % 360 - 180
    assert result["offset_min_deg"] - 1e-12 <= diff <= result["offset_max_deg"] + 1e-12


def test_png_preserves_rgb_and_marker_ambiguity():
    from kedalion.sim.dock_pixels import decode_png, png_bytes, read_png
    from kedalion.sim.docking_observability import render

    for kind, status in [
        ("directed", "INSIDE"),
        ("antipodal", "AMBIGUOUS"),
        ("missing", "MISSING"),
    ]:
        img = render((80.2, 59.8), 0, 0, kind)
        payload = png_bytes(img)
        np.testing.assert_equal(read_png(payload), img)
        assert decode_png(payload)["status"] == status
    damaged = bytearray(payload)
    damaged[-1] ^= 1
    with pytest.raises(ValueError):
        read_png(bytes(damaged))


def test_visible_bracket_needs_ordered_supported_samples():
    from kedalion.sim.dock_pixels import measure_angle, visible_bracket

    states = [
        measure_angle((80, 60), np.rint(radial(0, 30)), np.rint(radial(a, 40)))
        for a in [-7.5, 0, 7.5]
    ]
    assert visible_bracket([0, 1, 2], states) == "WITNESSED"
    assert visible_bracket([0, 1, 2], states[::-1]) == "NO_OBSERVED_BRACKET"
    assert visible_bracket([0, None, 2], states) == "TIMING_UNAVAILABLE"
    assert visible_bracket([0, 2, 1], states) == "TIMING_UNAVAILABLE"
    assert (
        visible_bracket([0, 1, 2], [states[0], {"status": "MISSING"}, states[-1]])
        == "ANGLE_UNAVAILABLE"
    )


def test_rendered_symmetry_and_height_do_not_disclose_the_hidden_truth():
    from kedalion.sim.docking_observability import render

    c = (82.4, 62.2)
    np.testing.assert_equal(
        render(c, 173, 0, "antipodal", height=0), render(c, 173, 180, "antipodal", height=1)
    )
    np.testing.assert_equal(
        render(c, -175, 15, "directed", height=0), render(c, -175, 15, "directed", height=1)
    )
    assert not np.array_equal(render(c, 0, 0, "directed"), render(c, 0, 180, "directed"))


def test_source_only_generation_and_independent_rehashed_refusal(tmp_path):
    from kedalion.evidence.bundle import write_manifest, write_sha256sums
    from kedalion.sim.docking_observability import generate, verify

    out = tmp_path / "study"
    report = generate(out)
    assert report["groups"] == 32
    assert report["still_attempts"] == 32 * 13 * 3 * 2
    assert report["sequences"] == 32 * 8
    assert report["decisive_attempts"] == 448
    assert report["unresolved_attempts"] == 2048
    assert report["false_decisive"] == 0
    assert report["truth_outside_interval"] == 0
    assert report["height_pairs_same_bytes"] == 32 * 13 * 3
    assert report["hidden_excursion_same_movies"] == 32
    assert verify(out)["report"] == report
    with pytest.raises(FileExistsError):
        generate(out)
    target = out / "receipts.jsonl"
    original_receipts = target.read_bytes()
    rows = [json.loads(s) for s in original_receipts.splitlines()]
    item = next(r for r in rows if r["status"] == "INSIDE" and abs(r["angle_deg"]) > 4)
    item["angle_deg"] *= -1
    target.write_text("".join(json.dumps(r) + "\n" for r in rows))
    write_manifest(out)
    write_sha256sums(out)
    with pytest.raises(ValueError, match="receipt"):
        verify(out)
    target.write_bytes(original_receipts)
    movie_file = out / "movies.jsonl"
    movies = [json.loads(line) for line in movie_file.read_bytes().splitlines()]
    forward = next(m for m in movies if m["history"] == "forward")
    forward["times"] = forward["times"][::-1]
    movie_file.write_text("".join(json.dumps(m) + "\n" for m in movies))
    write_manifest(out)
    write_sha256sums(out)
    with pytest.raises(ValueError, match="ordering"):
        verify(out)
