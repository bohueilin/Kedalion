"""The desktop and 360 px plates must show the same real crops, insets, and absolute scale."""

import base64
import hashlib
import importlib.util
import json
import struct
import zlib
from pathlib import Path

import numpy as np
import pytest

from kedalion.sim.card_interventions import make_card

ROOT = Path(__file__).resolve().parents[2]
FIGURES = ROOT / "docs/design/figures"
REPORT = "e2a4acbb56e4bf9a76ac4dd211512377ba8203fe59906d6345d8b0a373a08565"


def read_plate(name):
    raw = (FIGURES / name).read_bytes()
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    width, height, depth, mode, comp, filt, interlace = struct.unpack(">2I5B", raw[16:29])
    assert (depth, mode, comp, filt, interlace) == (8, 2, 0, 0, 0)
    offset, chunks = 8, []
    while offset < len(raw):
        size, kind = struct.unpack(">I4s", raw[offset : offset + 8])
        if kind == b"IDAT":
            chunks.append(raw[offset + 8 : offset + 8 + size])
        offset += size + 12
    rows = np.frombuffer(zlib.decompress(b"".join(chunks)), np.uint8).reshape(height, 1 + 3 * width)
    assert not np.any(rows[:, 0])
    return rows[:, 1:].reshape(height, width, 3), hashlib.sha256(raw).hexdigest()


def check_raster(image, placement, sample):
    x, y, zoom = placement
    expected = sample.repeat(zoom, axis=0).repeat(zoom, axis=1)
    h, w = expected.shape[:2]
    np.testing.assert_array_equal(image[y : y + h, x : x + w], expected)


@pytest.mark.parametrize("layout", ["desktop", "mobile"])
def test_real_plate_full_fields_notch_insets_and_scale(layout):
    metadata = json.loads((FIGURES / "codec-card-example.json").read_bytes())
    version = metadata["layouts"][layout]
    image, digest = read_plate(version["file"])
    assert digest == metadata["png_sha256" if layout == "desktop" else "mobile_png_sha256"]
    if layout == "mobile":
        assert image.shape[1] == 360
    palette = np.array(metadata["difference_palette_rgb"], dtype=np.uint8)
    assert palette.shape == (4, 3)
    assert np.all(np.diff(palette.astype(int), axis=0) < 0)
    assert np.max(np.ptp(palette.astype(int), axis=1)) < 30
    assert metadata["notch_xy"] == [36, 19]
    for row in metadata["rows"]:
        source = make_card(27924, -1, 1, row["family"])
        observed = np.frombuffer(
            zlib.decompress(base64.b64decode(row["decoded_zlib_base64"])), dtype=np.uint8
        ).reshape(48, 64)
        fields = version["panels"][row["family"]]
        delta = np.abs(source.astype(int) - observed)
        check_raster(image, fields["delta"], palette[delta])
        for channel, field in (("source", source), ("decoded", observed)):
            rgb = np.repeat(field[:, :, None], 3, axis=2)
            check_raster(image, fields[channel], rgb)
            if row["family"] == "notch":
                crop = metadata["inset_crop_xywh"]
                assert crop[0] <= 36 < crop[0] + crop[2] and crop[1] <= 19 < crop[1] + crop[3]
                x, y, w, h = crop
                expanded = fields[channel + "_inset"]
                assert expanded[2] >= 6 * fields[channel][2]
                check_raster(image, expanded, rgb[y : y + h, x : x + w])
    assert metadata["score_report_sha256"] == REPORT
    assert metadata["clean_trajectory_mm_display"] == {
        "source_guarded": "5.95",
        "decoded_raw": "6.18",
        "decoded_guarded": "19.57",
    }
    assert metadata["legend_labels"] == [0, 1, 2, 3]


def test_render_refuses_an_unbound_media_receipt_before_using_its_values(tmp_path):
    module_path = ROOT / "tools/render_codec_plate.py"
    assert module_path.is_file(), "the plate needs its tracked offline generator"
    spec = importlib.util.spec_from_file_location("render_codec_plate", module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    (tmp_path / "corpus-receipt.json").write_text("{}")
    with pytest.raises(ValueError, match="digest"):
        module.read_sources(tmp_path, tmp_path / "absent.json")
