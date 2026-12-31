"""The capture clock dispatches at most one guarded operation per absolute slot."""

import hashlib
import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest


def fixture_loop(
    *, slots=4, stall=False, max_bytes=1000, inject_delay=False, image_dir=None, early=False
):
    from kedalion.lerobot_adapters.buffered_recording import buffered_record_loop

    events = []
    keyboard = {"exit_early": False}
    delayed = False
    now = 0

    def wait(seconds):
        nonlocal delayed, now
        if inject_delay and not delayed:
            seconds += 0.1
            delayed = True
        # The real sleep lets the worker finish its slot. A busy computer oversleeps, so the
        # recorder is told only the time it asked for.
        time.sleep(seconds)
        now += round(seconds * 1_000_000_000)

    image = np.zeros((2, 2, 3), dtype=np.uint8)
    features = {"observation.images.wrist": {"dtype": "video", "shape": image.shape}}

    def observe():
        events.append(("observe", threading.current_thread().name))
        image[:] += 1
        return {"wrist": image}

    def act():
        nonlocal now
        if stall:
            now += 70_000_000
        if early:
            keyboard["exit_early"] = True
        return {"joint": 1.0}

    def write(frame):
        image = frame["observation.images.wrist"].copy()
        events.append(("add", image))
        if image_dir:
            assert any(k == "clock_exit" for k, _ in events)
            with (image_dir / f"{int(image[0, 0, 0])}.ppm").open("xb") as output:
                events.append(("image_open", output.name))
                output.write(b"P6\n2 2\n255\n" + image.tobytes())
                events.append(("image_write", output.tell()))
            events.append(("image_close", output.closed))

    def clock_runner(fn):
        fn(threading.Event())
        events.append(("clock_exit", None))

    def build(features, data, prefix):
        if prefix == "observation":
            return {"observation.images.wrist": data["wrist"]}
        return {"action": data["joint"]}

    robot = SimpleNamespace(
        get_observation=observe, send_action=lambda a: events.append(("send", a))
    )
    side = SimpleNamespace(
        set_capture_slot=lambda *s: events.append(("slot", s)),
        record_capture_skip=lambda *s: events.append(("skip", s)),
        finish_without_action=lambda flags: events.append(("suppressed", flags)),
    )
    dataset = SimpleNamespace(fps=20, features=features, add_frame=write)

    def capture(**options):
        return buffered_record_loop(
            sidecar=side,
            robot=robot,
            teleop=SimpleNamespace(get_action=act),
            dataset=dataset,
            events=keyboard,
            now_ns=lambda: now,
            sleep=wait,
            fps=20,
            control_time_s=slots / 20,
            single_task="test",
            robot_observation_processor=lambda o: o,
            teleop_action_processor=lambda pair: pair[0],
            robot_action_processor=lambda pair: pair[0],
            clock_runner=clock_runner,
            build_frame=build,
            max_bytes=max_bytes,
            **options,
        )

    return capture, events


def test_capture_boundary_precedes_deferred_native_writes():
    capture, events = fixture_loop()
    episode = capture(
        defer_replay=True, on_capture_end=lambda: events.append(("capture_end", None))
    )
    assert "capture_end" == events[-1][0]
    assert not any(kind == "add" for kind, _ in events)
    report = episode.replay()
    assert report.captured_slots == [0, 1, 2, 3]
    assert sum(kind == "add" for kind, _ in events) == 4
    with pytest.raises(RuntimeError, match="already consumed"):
        episode.replay()


def test_preallocates_and_replays_after_clock_returns():
    capture, events = fixture_loop()
    report = capture()
    assert report.captured_slots == [0, 1, 2, 3]
    assert [v[0] for k, v in events if k == "slot"] == report.captured_slots
    assert [v[1] for k, v in events if k == "slot"] == [
        report.grid_start_ns + i * 50_000_000 for i in report.captured_slots
    ]
    assert all(v == "kedalion-record-io" for k, v in events if k == "observe")
    assert len([k for k, v in events if k == "send"]) == 4
    assert max(i for i, (k, v) in enumerate(events) if k == "clock_exit") < min(
        i for i, (k, v) in enumerate(events) if k == "add"
    )
    for index, image in enumerate(v for k, v in events if k == "add"):
        assert np.all(image == index + 1)
        assert (
            report.raw_frames[index]["observation.images.wrist"]
            == hashlib.sha256(image).hexdigest()
        )


def test_expired_intent_is_never_dispatched():
    capture, events = fixture_loop(stall=True)
    with pytest.raises(RuntimeError, match="expired"):
        capture()
    assert not any(k in ("send", "add") for k, v in events)
    assert any(k == "suppressed" for k, v in events)


def test_ring_budget_refuses_before_first_bus_read():
    capture, events = fixture_loop(max_bytes=40)
    with pytest.raises(ValueError, match="budget"):
        capture()
    assert not events


def test_oversleep_records_every_expired_slot_without_dispatching_it():
    capture, events = fixture_loop(inject_delay=True, slots=5)
    report = capture()
    assert {1, 2} <= set(report.skipped_slots)
    assert sorted(report.skipped_slots + report.captured_slots) == list(range(5))
    assert [v[0] for k, v in events if k in ("slot", "skip")] == list(range(5))
    assert len([v for k, v in events if k == "send"]) == len(report.captured_slots)


def test_image_opens_writes_and_closes_follow_last_clock_tick(tmp_path):
    capture, events = fixture_loop(image_dir=tmp_path)
    report = capture()
    clock_end = [k for k, v in events].index("clock_exit")
    assert all(i > clock_end for i, (k, v) in enumerate(events) if k.startswith("image_"))
    for index, pins in enumerate(report.raw_frames):
        output = (tmp_path / f"{index + 1}.ppm").read_bytes()
        assert output.startswith(b"P6\n2 2\n255\n")
        assert (
            hashlib.sha256(output.split(b"\n", 3)[3]).hexdigest()
            == pins["observation.images.wrist"]
        )


def test_early_exit_discards_pending_intent_and_returns_without_dataset_frame():
    capture, events = fixture_loop(early=True)
    report = capture()
    assert len(report.raw_frames) == 0
    assert not any(k in ("send", "add") for k, v in events)
    assert any(k == "suppressed" for k, v in events)


def test_native_replay_and_streaming_encoder_retain_same_order(tmp_path):
    pytest.importorskip("lerobot.datasets")
    import av
    import pyarrow.parquet as pq

    from kedalion.lerobot_adapters.buffered_recording import buffered_record_loop
    from kedalion.lerobot_adapters.recording_dataset import create_recording_dataset

    cameras = ["top", "wrist_left", "wrist_right"]
    shape = (96, 128, 3)
    features = {
        **{
            f"observation.images.{camera}": {
                "dtype": "video",
                "shape": shape,
                "names": ["height", "width", "channels"],
            }
            for camera in cameras
        },
        "action": {"dtype": "float32", "shape": (1,), "names": ["joint.pos"]},
    }
    data = np.arange(4) * 40 + 32
    profiles = []
    for streaming in (False, True):
        root = tmp_path / ("stream" if streaming else "png")
        ds = create_recording_dataset(
            "local/replay",
            10,
            root=root,
            image_writer_threads=0,
            features=features,
            streaming_encoding=streaming,
        )
        values = iter(data)

        def observe(values=values):
            value = next(values)
            return {camera: np.full(shape, value + i, np.uint8) for i, camera in enumerate(cameras)}

        def act():
            return {"joint.pos": 0.5}

        side = SimpleNamespace(
            set_capture_slot=lambda *_: None, record_capture_skip=lambda *_: None
        )
        try:
            report = buffered_record_loop(
                sidecar=side,
                robot=SimpleNamespace(get_observation=observe, send_action=lambda _: None),
                teleop=SimpleNamespace(get_action=act),
                dataset=ds,
                fps=10,
                control_time_s=0.4,
                events={},
                single_task="fixture",
                robot_observation_processor=lambda v: v,
                teleop_action_processor=lambda v: v[0],
                robot_action_processor=lambda v: v[0],
            )
            assert report.captured_slots == [0, 1, 2, 3]
            ds.save_episode(parallel_encoding=False)
        finally:
            ds.finalize()
        table = pq.read_table(next((root / "data").rglob("*.parquet")))
        assert table["frame_index"].to_pylist() == report.captured_slots
        decoded = {}
        for i, camera in enumerate(cameras):
            key = f"observation.images.{camera}"
            with av.open(str(next((root / "videos" / key).rglob("*.mp4")))) as container:
                frames = [f.to_ndarray(format="rgb24") for f in container.decode(video=0)]
            assert len(frames) == len(data)
            np.testing.assert_allclose([frame.mean() for frame in frames], data + i, atol=4)
            decoded[key] = [hashlib.sha256(frame).hexdigest() for frame in frames]
        profiles.append((table.to_pylist(), report.raw_frames, decoded))
    assert profiles[0] == profiles[1]
