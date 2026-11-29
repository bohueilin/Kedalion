"""Publish a locally generated video only after its complete decoder receipt is checked."""

import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory


def publish_clip(destination, expected_frames, encode_and_decode):
    """Retry a terminated native process on a fresh clip; semantic errors remain final."""
    dest = Path(destination)
    if dest.exists():
        raise FileExistsError(dest)
    if type(expected_frames) is not int or expected_frames < 1:
        raise ValueError("expected a nonempty source sequence")
    with TemporaryDirectory(dir=dest.parent) as directory:
        for attempt in range(1, 4):
            clip = Path(directory) / f"clip-{attempt}.mp4"
            try:
                receipt = encode_and_decode(clip)
            except ChildProcessError:
                if attempt == 3:
                    raise
                continue
            if (
                clip.is_symlink()
                or not clip.is_file()
                or clip.stat().st_size == 0
                or receipt.get("frames") != expected_frames
                or receipt.get("pts_checked") is not True
            ):
                raise ValueError("missing frames or invalid presentation-time proof")
            digest = hashlib.sha256(clip.read_bytes()).hexdigest()
            if receipt.get("sha256") != digest:
                raise ValueError("completed movie bytes differ from the decoder receipt")
            os.link(clip, dest)
            return {"attempts": attempt, "frames": expected_frames, "sha256": digest}
    raise ValueError("no verified local video")
