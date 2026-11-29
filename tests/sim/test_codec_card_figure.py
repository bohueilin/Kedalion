"""A shared figure retains recoverable source pixels, observations and decisions."""

import base64
import hashlib
import json
import zlib
from pathlib import Path

import numpy as np

from kedalion.sim.card_abstention import classify_card
from kedalion.sim.card_interventions import make_card

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "docs/design/figures"


def test_first_registered_start_binds_actual_frames_and_visible_differences():
    metadata = json.loads((FOLDER / "codec-card-example.json").read_text())
    spec = json.loads((ROOT / "docs/protocols/codec-card-study.json").read_text())
    assert metadata["group"] == spec["groups"]["confirmation"][0]
    assert (metadata["direction"], metadata["task"]) == (-1, 1)
    assert [r["family"] for r in metadata["rows"]] == ["clean", "notch"]
    assert (
        hashlib.sha256((FOLDER / "codec-card-example.png").read_bytes()).hexdigest()
        == metadata["png_sha256"]
    )
    for row in metadata["rows"]:
        raw = make_card(metadata["group"], -1, 1, row["family"])
        observed = np.frombuffer(
            zlib.decompress(base64.b64decode(row["decoded_zlib_base64"])), np.uint8
        ).reshape(48, 64)
        assert hashlib.sha256(observed.tobytes()).hexdigest() == row["decoded_sha256"]
        assert hashlib.sha256(raw.tobytes()).hexdigest() == row["source_sha256"]
        assert int(np.count_nonzero(raw != observed)) == row["changed_pixels"]
        assert int(np.abs(raw.astype(int) - observed).max()) == row["max_delta"]
        assert classify_card(raw) == row["source_decision"]
        assert classify_card(observed) == row["decoded_decision"]
        assert (
            row["media_frame_index"] % spec["video"]["repeats"] == spec["video"]["primary_repeat"]
        )
