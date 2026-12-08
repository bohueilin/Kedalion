"""Native thread-pool startup and recording, with no camera or robot."""

import subprocess
import sys
import threading
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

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


@pytest.mark.parametrize("failure_index", [0, 1, 5, 11])
@pytest.mark.parametrize(
    "interrupted_after_start", [False, True], ids=["before-start", "after-start"]
)
def test_partial_native_thread_start_finalizes_dataset_and_stops_all_workers(
    monkeypatch, tmp_path, interrupted_after_start, failure_index
):
    writer_module = pytest.importorskip("lerobot.datasets.image_writer")
    from lerobot.datasets import LeRobotDataset

    original_start, original_finalize = threading.Thread.start, LeRobotDataset.finalize
    started = []
    finalized = []

    def start(thread):
        if thread._target is writer_module.worker_thread_loop:
            if len(started) == failure_index:
                if interrupted_after_start:
                    original_start(thread)
                    started.append(thread)
                raise RuntimeError("image worker start failed")
            started.append(thread)
        return original_start(thread)

    def finalize(dataset):
        original_finalize(dataset)
        finalized.append(dataset)

    monkeypatch.setattr(threading.Thread, "start", start)
    monkeypatch.setattr(LeRobotDataset, "finalize", finalize)
    with pytest.raises(RuntimeError, match="image worker start failed") as exc:
        make_dataset(tmp_path / "capture")
    assert "fresh dataset root" in str(exc.value.__notes__)
    assert (tmp_path / "capture").is_dir()
    assert len(started) == failure_index + int(interrupted_after_start)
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


@pytest.mark.parametrize(
    "saved_count,stall",
    [(3, False), (0, True), (3, True)],
    ids=["saved", "stalled-image-queue", "saved-and-stalled"],
)
def test_unconfirmed_driver_exits_with_native_writer_pool(tmp_path, saved_count, stall):
    pytest.importorskip("lerobot.datasets.image_writer")
    result = subprocess.run(
        [sys.executable, __file__, str(tmp_path), str(int(stall)), str(saved_count)],
        cwd=Path(__file__).resolve().parents[3],
        capture_output=True,
        text=True,
        timeout=35,
        check=False,
    )
    assert result.returncode == 1, result.stderr
    assert "ConnectionError: fixture partial connect" in result.stderr
    assert "shutdown unconfirmed" in result.stderr
    assert "sidecar closed" in result.stdout
    assert "12 live workers" in result.stdout
    from lerobot.datasets import LeRobotDataset

    if not saved_count:
        assert not list((tmp_path / "capture/data").rglob("*.parquet"))
        return
    saved = LeRobotDataset("local/thread-start", root=tmp_path / "capture")
    assert saved.num_episodes == 3 and len(saved) == 15
    assert [int(saved[i]["action"].item()) for i in range(15)] == list(range(15))


def test_unconfirmed_driver_preserves_committed_av1_video(tmp_path):
    pytest.importorskip("lerobot.datasets.image_writer")
    import av
    from lerobot.datasets import LeRobotDataset

    result = subprocess.run(
        [sys.executable, __file__, str(tmp_path), "0", "1", "video"],
        cwd=Path(__file__).resolve().parents[3],
        capture_output=True,
        text=True,
        timeout=45,
    )
    assert result.returncode == 1, result.stderr
    assert "ConnectionError: fixture partial connect" in result.stderr
    assert "shutdown unconfirmed" in result.stderr
    root = tmp_path / "capture"
    (mp4,) = (root / "videos").rglob("*.mp4")
    with av.open(str(mp4)) as recording:
        stream = recording.streams.video[0]
        assert stream.codec_context.codec.name in {"av1", "libdav1d"}
        assert sum(1 for _ in recording.decode(stream)) == 5
    saved = LeRobotDataset("local/thread-start", root=root, video_backend="pyav")
    assert saved.num_episodes == 1 and len(saved) == 5
    for i in range(5):
        row = saved[i]
        assert row["action"].item() == i
        frame = row["observation.images.wrist"]
        assert tuple(frame.shape) == (3, 96, 96)
        assert frame.mean().item() == pytest.approx(i * 40 / 255, abs=0.03)


def run_partial_connect(folder, stall, saved_count, video=False):
    from kedalion.lerobot_adapters import rollout_driver as driver

    if video:
        from kedalion.bringup.storage import load_recording_config

        root = Path(__file__).resolve().parents[3]
        config = load_recording_config(root / "configs/data/recording.yaml", require_frozen=False)
        inner = SimpleNamespace(
            name="fixture",
            cameras={"wrist": object()},
            action_features={"joint.pos": float},
            observation_features={"wrist": (96, 96, 3)},
        )
        args = SimpleNamespace(
            repo_id="local/thread-start", fps=30, dataset_root=folder / "capture"
        )
        dataset = driver._dataset(args, inner, config)
    else:
        dataset = make_dataset(folder / "capture")

    def add(i):
        dataset.add_frame(
            {
                "observation.images.wrist": np.full((96, 96, 3), min(i * 40, 255), dtype=np.uint8)
                if video
                else np.full((8, 8, 3), i, dtype=np.uint8),
                "action": np.array([i], dtype=np.float32),
                "task": "fixture",
            }
        )

    def connect():
        for episode in range(saved_count):
            for i in range(5):
                add(episode * 5 + i)
            dataset.save_episode()
        if video:
            add(100)  # The unconfirmed exit must keep this frame outside both media and rows.
        if stall:
            from lerobot.datasets import image_writer

            # Simulate a disk operation that never returns on the native daemon workers.
            started, blocked = threading.Event(), threading.Event()

            def stalled_write(*args):
                started.set()
                blocked.wait()

            image_writer.write_image = stalled_write
            for i in range(20):
                add(100 + i)
            assert started.wait(2)
        workers = dataset.writer.image_writer.threads
        print(f"{sum(worker.is_alive() for worker in workers)} live workers")
        raise ConnectionError("fixture partial connect")

    robot = SimpleNamespace(
        connect=connect,
        is_connected=False,
        connect_attempted=True,
        state=None,
        check_estop=lambda: None,
        inner=SimpleNamespace(
            inner=SimpleNamespace(name="fixture"), close_sidecar=lambda: print("sidecar closed")
        ),
        link=SimpleNamespace(paused=nullcontext, armed=False, monitor_closed=None, relay=None),
    )
    policy = SimpleNamespace(
        wait_ready=lambda: {"checkpoint_sha256": "fixture", "n_action_steps": 25},
        close=lambda: None,
    )
    with (
        patch.object(driver, "KedalionGuarded", return_value=robot),
        patch.object(driver, "PolicyLink", return_value=policy),
        patch.object(driver, "load_recording_config", return_value=None),
        patch.object(driver, "_dataset", return_value=dataset),
    ):
        driver.main(
            [
                "--session-dir",
                str(folder),
                "--session-id",
                "fixture",
                "--supervising-human",
                "fixture",
                "--armed-guards",
                str(folder / "absent"),
                "--policy-path",
                "fixture",
                "--checkpoint-sha256",
                "fixture",
                "--fps",
                "30",
                "--episode-time-s",
                "1",
                "--task",
                "fixture",
                "--repo-id",
                "local/fixture",
                "--dataset-root",
                str(folder / "capture"),
            ]
        )


def test_readonly_metadata_close_preserves_primary_exit(tmp_path):
    pytest.importorskip("lerobot.datasets")
    child = subprocess.run(
        [sys.executable, __file__, str(tmp_path), "readonly-meta"],
        capture_output=True,
        text=True,
        timeout=35,
    )
    assert child.returncode == 1, child.stderr
    assert "ConnectionError: primary session error" in child.stderr
    assert "PermissionError" in child.stderr


def run_readonly_meta(folder):
    from kedalion.cleanup import cleanup_steps
    from kedalion.lerobot_adapters.recording_dataset import close_saved_recording

    dataset = make_dataset(folder / "capture")
    dataset.add_frame(
        {
            "observation.images.wrist": np.zeros((8, 8, 3), dtype=np.uint8),
            "action": np.array([0], dtype=np.float32),
            "task": "fixture",
        }
    )
    dataset.save_episode()
    (dataset.root / "meta").chmod(0o555)
    try:
        raise ConnectionError("primary session error")
    except ConnectionError as error:
        with cleanup_steps(error) as attempt, attempt():
            close_saved_recording(dataset)
        raise


if __name__ == "__main__" and sys.argv[2] == "readonly-meta":
    run_readonly_meta(Path(sys.argv[1]))
elif __name__ == "__main__":
    run_partial_connect(
        Path(sys.argv[1]), bool(int(sys.argv[2])), int(sys.argv[3]), sys.argv[4:] == ["video"]
    )


def test_file_cleanup_errors_preserve_independent_metadata_close():
    from unittest.mock import Mock

    from kedalion.lerobot_adapters.recording_dataset import close_saved_recording

    dataset = Mock()
    dataset.writer.image_writer.abandon.side_effect = RuntimeError("image cleanup failed")
    dataset.writer.close_writer.side_effect = OSError("data footer failed")
    dataset.meta.finalize.side_effect = OSError("metadata footer failed")
    with pytest.raises(RuntimeError, match="image cleanup failed") as exc:
        close_saved_recording(dataset)
    assert dataset.writer._finalized is dataset._is_finalized is True
    assert "data footer failed" in exc.value.__notes__[0]
    assert "metadata footer failed" in exc.value.__notes__[1]
    dataset.writer.flush_pending_videos.assert_not_called()
    dataset.save_episode.assert_not_called()
    dataset.finalize.assert_not_called()


@pytest.mark.parametrize("confirmed", [False, True])
@pytest.mark.parametrize("point", ["rows", "encode", "append"])
def test_interrupted_three_camera_save_preserves_indexed_prefix(tmp_path, confirmed, point):
    pytest.importorskip("lerobot.datasets")
    import pyarrow.parquet as pq

    from kedalion.bringup.training_view import _check_frames
    from kedalion.lerobot_adapters.recording_dataset import close_saved_recording

    cameras = [f"observation.images.{name}" for name in ("top", "left", "right")]
    root = tmp_path / "capture"
    dataset = create_recording_dataset(
        "local/interruption",
        10,
        root=root,
        features={
            **{
                camera: {"dtype": "video", "shape": (32, 32, 3), "names": ["h", "w", "c"]}
                for camera in cameras
            },
            "action": {"dtype": "float32", "shape": (2,), "names": ["left", "right"]},
        },
        image_writer_threads=0,
    )

    def add_episode():
        for i in range(5):
            dataset.add_frame(
                {
                    **{cam: np.full((32, 32, 3), i, dtype=np.uint8) for cam in cameras},
                    "task": "fixture",
                    "action": np.array([i, i], dtype=np.float32),
                }
            )

    add_episode()
    dataset.save_episode(parallel_encoding=False)
    add_episode()
    method = {
        "rows": "_save_episode_data",
        "encode": "_encode_temporary_episode_video",
        "append": "_save_episode_video",
    }[point]
    original = getattr(dataset.writer, method)

    def interrupt(*args, **kwargs):
        if point == "encode" and args[0] == cameras[1]:
            raise KeyboardInterrupt(point)
        result = original(*args, **kwargs)
        if point == "rows" or (point == "append" and args[0] == cameras[2]):
            raise KeyboardInterrupt(point)
        return result

    with patch.object(dataset.writer, method, interrupt), pytest.raises(KeyboardInterrupt):
        dataset.save_episode(parallel_encoding=False)
    if confirmed:
        dataset.finalize()
    else:
        close_saved_recording(dataset)
    (shard,) = (root / "data").rglob("*.parquet")
    (meta,) = (root / "meta/episodes").rglob("*.parquet")
    (episode,) = pq.read_table(meta).to_pylist()
    assert episode["length"] == 5
    _check_frames(root, {shard.relative_to(root): [(0, 0, episode["length"])]}, [0], {"action": 2})


def test_interrupted_metadata_commit_keeps_marker_and_refuses_training(tmp_path):
    pytest.importorskip("lerobot.datasets")
    import json

    from kedalion.bringup.training_view import _derive, _inventory

    dataset = make_dataset(tmp_path / "capture")
    dataset.add_frame(
        {
            "observation.images.wrist": np.zeros((8, 8, 3), dtype=np.uint8),
            "action": np.array([0], dtype=np.float32),
            "task": "fixture",
        }
    )
    commit = dataset.meta.save_episode

    def interrupt(*args):
        commit(*args)
        raise KeyboardInterrupt("metadata")

    with patch.object(dataset.meta, "save_episode", interrupt), pytest.raises(KeyboardInterrupt):
        dataset.save_episode()
    with pytest.raises(ValueError, match="reached episode metadata"):
        dataset.finalize()
    marker = dataset.root / "meta/interrupted-save.json"
    assert json.loads(marker.read_text()) == {"episode": 0, "row_start": 0, "row_stop": 1}
    with pytest.raises(ValueError, match="unresolved interrupted save"):
        _derive(dataset.root, _inventory(dataset.root), {}, {}, [])
