"""A stopped encoder cannot publish partial generated media or consume a successful clip twice."""

import hashlib

import pytest


def test_interrupted_writer_retries_private_path_and_publishes_only_the_verified_clip(tmp_path):
    from kedalion.lerobot_adapters.generated_clip_publish import publish_clip

    out = tmp_path / "episode.mp4"
    calls = []

    def work(path):
        assert not out.exists() and not path.exists()
        calls.append(path)
        if len(calls) == 1:
            path.write_bytes(b"incomplete")
            raise ChildProcessError("encoder stopped")
        path.write_bytes(b"completed local movie")
        return {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "frames": 31,
            "pts_checked": True,
        }

    result = publish_clip(out, 31, work)
    assert out.read_bytes() == b"completed local movie" and result["attempts"] == 2
    assert calls[0] != calls[1] and list(tmp_path.iterdir()) == [out]
    with pytest.raises(FileExistsError):
        publish_clip(out, 31, work)
    assert len(calls) == 2


@pytest.mark.parametrize("bad", ["digest", "length", "clock", "empty", "permanent"])
def test_semantic_mismatch_refuses_and_native_failure_is_bounded(tmp_path, bad):
    from kedalion.lerobot_adapters.generated_clip_publish import publish_clip

    out = tmp_path / "clip.mp4"
    seen = []

    def work(path):
        seen.append(path)
        path.write_bytes(b"" if bad == "empty" else b"clip")
        if bad == "permanent":
            raise ChildProcessError("native termination")
        return {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()
            if bad != "digest"
            else "0" * 64,
            "frames": 30 if bad == "length" else 31,
            "pts_checked": bad != "clock",
        }

    with pytest.raises((ValueError, ChildProcessError)):
        publish_clip(out, 31, work)
    assert not out.exists() and not list(tmp_path.iterdir())
    assert len(seen) == (3 if bad == "permanent" else 1)
