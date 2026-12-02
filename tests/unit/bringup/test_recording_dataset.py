"""Native thread-pool startup and recording, with no camera or robot."""

import threading

import numpy as np
import pytest

from kedalion.lerobot_adapters.recording_dataset import create_recording_dataset


def make_dataset(folder):
    return create_recording_dataset(
        "local/thread-start",
        30,
        root=folder,
        robot_type="fixture",
        features={
            "observation.images.wrist": {
                "dtype": "image",
                "shape": (8, 8, 3),
                "names": ["height", "width", "channels"],
            },
            "action": {"dtype": "float32", "shape": (1,), "names": ["joint.pos"]},
        },
        image_writer_threads=12,
        use_videos=False,
        streaming_encoding=False,
    )


@pytest.mark.parametrize("interrupted_after_start", [False, True])
def test_partial_native_thread_start_finalizes_dataset_and_stops_all_workers(
    monkeypatch, tmp_path, interrupted_after_start
):
    writer_module = pytest.importorskip("lerobot.datasets.image_writer")
    from lerobot.datasets import LeRobotDataset

    original_start, original_finalize = threading.Thread.start, LeRobotDataset.finalize
    started = []
    finalized = []

    def start(thread):
        if thread._target is writer_module.worker_thread_loop:
            if len(started) == 1:
                if interrupted_after_start:
                    original_start(thread)
                    started.append(thread)
                raise RuntimeError("second image worker start failed")
            started.append(thread)
        return original_start(thread)

    def finalize(dataset):
        original_finalize(dataset)
        finalized.append(dataset)

    monkeypatch.setattr(threading.Thread, "start", start)
    monkeypatch.setattr(LeRobotDataset, "finalize", finalize)
    with pytest.raises(RuntimeError, match="second image worker start failed"):
        make_dataset(tmp_path / "capture")
    assert len(started) == 1 + int(interrupted_after_start)
    for worker in started:
        worker.join(2)
        assert not worker.is_alive()
    assert len(finalized) == 1
    assert finalized[0].writer.image_writer is None and finalized[0].num_episodes == 0


def test_native_recording_pool_saves_pixels_and_episode_then_releases_threads(tmp_path):
    writer_module = pytest.importorskip("lerobot.datasets.image_writer")
    from PIL import Image

    folder = tmp_path / "capture"
    dataset = make_dataset(folder)
    writer = dataset.writer.image_writer
    pixels = np.arange(8 * 8 * 3, dtype=np.uint8).reshape(8, 8, 3)
    try:
        assert isinstance(writer, writer_module.AsyncImageWriter)
        assert writer.num_processes == 0 and len(writer.threads) == writer.num_threads == 12
        dataset.add_frame(
            {
                "observation.images.wrist": pixels,
                "action": np.array([0.25], dtype=np.float32),
                "task": "fixture",
            }
        )
        writer.wait_until_done()
        (png,) = folder.rglob("*.png")
        with Image.open(png) as captured:
            np.testing.assert_array_equal(np.asarray(captured), pixels)
        dataset.save_episode()
    finally:
        dataset.finalize()
    assert dataset.num_episodes == 1 and dataset.writer.image_writer is None
    assert all(not worker.is_alive() for worker in writer.threads)
