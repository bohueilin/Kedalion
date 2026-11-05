"""Post-episode decode check of the encoded videos (appendix Table 6 encoder drops).

After LeRobotDataset.save_episode, dataset.meta.latest_episode holds the episode's length and,
per video key, its file (chunk_index, file_index) and segment [from_timestamp, to_timestamp)
as one-element lists (lerobot v0.6.1 datasets/dataset_writer.py:506-584,
datasets/dataset_metadata.py:575-639); the file is meta.video_path formatted with them
(datasets/utils.py:105). The segment is decoded with PyAV the way lerobot's own fallback
decoder does it (datasets/video_utils.py:107-236: seek to the keyframe before the segment,
decode forward) and its frames are counted by kedalion.bringup.gate1_records.count_in_window.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from kedalion.bringup.gate1_records import count_in_window

IMAGE_PREFIX = "observation.images."  # lerobot utils/constants.py:25 OBS_IMAGES, then the camera


def decoded_frames(video: Path, from_s: float, to_s: float, fps: int) -> int:
    """Frames PyAV decodes from the segment [from_s, to_s) of one video file."""
    import av  # PyAV, installed with lerobot's dataset extra (facts-lerobot.md 1)

    with av.open(str(video)) as container:
        stream = container.streams.video[0]
        start = max(0, round(from_s / stream.time_base) - 1)
        container.seek(start, backward=True, any_frame=False, stream=stream)
        stamps = (
            float(frame.pts * stream.time_base)
            for frame in container.decode(stream)
            if frame.pts is not None
        )
        return count_in_window(stamps, from_s, to_s, fps)


def episode_decode_counts(dataset: Any) -> tuple[int, dict[str, int]]:
    """(frames recorded, frames decoded per camera) for the episode save_episode just wrote."""
    meta = dataset.meta
    episode = meta.latest_episode
    decoded = {}
    for key in meta.video_keys:
        video = Path(dataset.root) / meta.video_path.format(
            video_key=key,
            chunk_index=episode[f"videos/{key}/chunk_index"][0],
            file_index=episode[f"videos/{key}/file_index"][0],
        )
        decoded[key.removeprefix(IMAGE_PREFIX)] = decoded_frames(
            video,
            episode[f"videos/{key}/from_timestamp"][0],
            episode[f"videos/{key}/to_timestamp"][0],
            meta.fps,
        )
    return int(episode["length"][0]), decoded
