"""The video transfer comparison preserves independent starts, pairing and a fixed frame."""

import json
from pathlib import Path

PROTOCOLS = Path(__file__).resolve().parents[2] / "docs/protocols"


def test_codec_transfer_rosters_leave_every_known_effective_seed_outside_confirmation():
    old = json.loads((PROTOCOLS / "card-abstention-study.json").read_text())
    new = json.loads((PROTOCOLS / "codec-card-study.json").read_text())

    def seeds(spec, split):
        lo, hi = spec["groups"][split]
        return {spec["seed_base"] + i for i in range(lo, hi + 1)}

    ceiling = max(seeds(old, "confirmation"))
    dev, confirmation = (seeds(new, s) for s in ("development", "confirmation"))
    assert len(dev) == 8 and len(confirmation) == 32
    assert min(dev) > ceiling and min(confirmation) > max(dev)


def test_codec_feedback_primary_frame_has_two_observed_neighbors_and_missing_no_frame():
    new = json.loads((PROTOCOLS / "codec-card-study.json").read_text())
    video = new["video"]
    assert 0 < video["primary_repeat"] < video["repeats"] - 1
    assert video["missing_frames"] == 0
    assert set(new["families"]["confirmation"]) == {
        "clean",
        "style",
        "swap",
        "blank",
        "missing",
        "scramble",
        "notch",
        "off_axis",
        "multitone",
    }
    assert (
        new["weights_sha256"]
        == json.loads((PROTOCOLS / "card-abstention-study.json").read_text())["weights_sha256"]
    )
