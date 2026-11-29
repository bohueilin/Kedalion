"""The offline native codec path preserves the receipt of the exact observed frame."""

import hashlib
import json

import numpy as np
import pytest


@pytest.mark.parametrize(
    "ids, cards",
    [
        (["duplicate", "duplicate"], np.zeros((2, 48, 64), np.uint8)),
        (["one"], np.zeros((2, 48, 64), np.uint8)),
        (["missing"], [None]),
        (["one"], np.zeros((1, 64, 48), np.uint8)),
        (["one"], np.zeros((1, 48, 64), np.float32)),
        ([], np.empty((0, 48, 64), np.uint8)),
    ],
)
def test_invalid_frame_roster_never_creates_a_clip(tmp_path, ids, cards):
    from kedalion.lerobot_adapters.card_video import roundtrip_cards

    out = tmp_path / "clip"
    with pytest.raises(ValueError):
        roundtrip_cards(ids, cards, out)
    assert not out.exists()


def test_existing_destination_survives_attempted_recording(tmp_path):
    from kedalion.lerobot_adapters.card_video import roundtrip_cards

    marker = tmp_path / "retained"
    marker.write_bytes(b"original")
    with pytest.raises(FileExistsError):
        roundtrip_cards(["fixture"], np.zeros((1, 48, 64), np.uint8), tmp_path)
    assert list(tmp_path.iterdir()) == [marker]
    assert marker.read_bytes() == b"original"


def test_local_native_av1_reader_binds_ordered_indices_pts_and_original_rgb(tmp_path):
    from kedalion.lerobot_adapters.card_video import roundtrip_cards

    av = pytest.importorskip("av")
    pytest.importorskip("lerobot")
    count = 99
    cards = np.empty((count, 48, 64), np.uint8)
    for i, frame in enumerate(cards):
        bg = 224 if i % 2 else 24
        frame.fill(bg)
        frame[18:29, 16:48] = 255 - bg
    ids = [f"shown-{count - i}" for i in range(count)]
    out = tmp_path / "clip"
    result = roundtrip_cards(ids, cards, out)
    assert json.loads((out / "receipt.json").read_bytes()) == result
    media = out / "video.mp4"
    assert result["video_sha256"] == hashlib.sha256(media.read_bytes()).hexdigest()
    assert result["encoder_options"]["crf"] == "30"
    assert result["pixels_sha256"] == hashlib.sha256((out / "pixels.npz").read_bytes()).hexdigest()
    with (
        np.load(out / "pixels.npz", allow_pickle=False) as frames,
        av.open(str(media)) as container,
    ):
        expected = list(container.decode(video=0))
        assert len(expected) == count
        np.testing.assert_array_equal(frames["frame_ids"], ids)
        np.testing.assert_array_equal(frames["source_gray"], cards)
        np.testing.assert_array_equal(frames["pts"], [frame.pts for frame in expected])
        rgb = frames["decoded_rgb"]
        assert rgb.shape == (count, 3, 64, 64) and rgb.dtype == np.uint8
        np.testing.assert_array_equal(frames["decoded_gray"], rgb[:, 0, 8:56, :])
        for index, row in enumerate(result["frames"]):
            assert (row["id"], row["index"], row["pts"]) == (ids[index], index, expected[index].pts)
            frame = expected[index].to_ndarray(format="rgb24").transpose(2, 0, 1)
            np.testing.assert_array_equal(rgb[index], frame)
            assert row["source_gray_sha256"] == hashlib.sha256(cards[index].tobytes()).hexdigest()
            assert row["decoded_rgb_sha256"] == hashlib.sha256(frame.tobytes()).hexdigest()
            assert (
                row["decoded_gray_sha256"] == hashlib.sha256(frame[0, 8:56].tobytes()).hexdigest()
            )
            assert (frame[0, 29, 30] > frame[0, 1, 1]) == (index % 2 == 0)
