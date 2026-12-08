"""Opt-in supervised recording on an absolute grid, with deferred dataset image writes."""

from __future__ import annotations

import hashlib
import math
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction

import numpy as np

NS = 1_000_000_000
MAX_IMAGE_BYTES = 12 * 1024**3


@dataclass
class CaptureReport:
    grid_start_ns: int
    clock_end_ns: int
    planned_slots: int
    captured_slots: list[int]
    skipped_slots: list[int]
    raw_frames: list[dict[str, str]]
    image_bytes_reserved: int
    post_loop_save_ns: int


@dataclass
class BufferedEpisode:
    _replay: Callable[[], CaptureReport] | None

    def replay(self) -> CaptureReport:
        append, self._replay = self._replay, None
        if append is None:
            raise RuntimeError("buffered episode already consumed")
        return append()


def buffered_record_loop(
    *,
    sidecar,
    robot,
    teleop,
    dataset,
    events,
    fps,
    control_time_s,
    single_task,
    robot_observation_processor,
    teleop_action_processor,
    robot_action_processor,
    clock_runner=None,
    defer_replay=False,
    on_capture_end=None,
    build_frame=None,
    max_bytes=MAX_IMAGE_BYTES,
    now_ns=time.perf_counter_ns,
    sleep=time.sleep,
):
    """Capture one dataset episode. The caller retains save_episode and shutdown ownership.

    clock_runner(fn) runs fn(stop_event) once and joins it before returning. All robot
    and sidecar calls use the single IO worker. The clock never waits for a busy worker.
    """
    if type(fps) is not int or fps <= 0 or dataset.fps != fps:
        raise ValueError("capture requires matching positive integer recording and dataset fps")
    if teleop is None or isinstance(teleop, list):
        raise ValueError("buffered capture requires one bimanual teleoperator")
    count = math.ceil(Fraction(str(control_time_s)) * fps)
    if count < 1:
        raise ValueError("capture duration must cover at least one slot")
    if build_frame is None:
        from lerobot.utils.feature_utils import build_dataset_frame as build_frame

    shapes = {
        key: tuple(feature["shape"])
        for key, feature in dataset.features.items()
        if feature["dtype"] in ("image", "video")
    }
    if not shapes or any(len(s) != 3 or s[2] != 3 or min(s) < 1 for s in shapes.values()):
        raise ValueError("buffered capture requires RGB image features in HWC order")
    reserved = count * sum(math.prod(s) for s in shapes.values())
    budget = min(max_bytes, MAX_IMAGE_BYTES)
    if reserved > budget:
        raise ValueError(f"capture requires {reserved} image bytes, budget {budget}")
    images = {key: np.empty((count, *shape), dtype=np.uint8) for key, shape in shapes.items()}

    jobs = queue.SimpleQueue()
    busy = threading.Lock()
    errors = []
    skipped = []
    captured = []
    rows = []
    grid = end = visited = 0
    cancel = threading.Event()

    def scheduled(slot):
        return grid + slot * NS // fps

    def record_skip(index):
        sidecar.record_capture_skip(index, scheduled(index))
        skipped.append(index)

    def capture(index, stamp):
        if now_ns() >= scheduled(index + 1):
            record_skip(index)
            return
        sidecar.set_capture_slot(index, scheduled(index), stamp)
        obs = robot.get_observation()
        processed = robot_observation_processor(obs)
        observation = build_frame(dataset.features, processed, prefix="observation")
        action = teleop_action_processor((teleop.get_action(), obs))
        command = robot_action_processor((action, obs))
        if cancel.is_set() or events.get("exit_early"):
            sidecar.finish_without_action(["CAPTURE_CANCELLED"])
            skipped.append(index)
            return
        if now_ns() >= scheduled(index + 1):
            sidecar.finish_without_action(["CAPTURE_INTENT_EXPIRED"])
            raise RuntimeError(f"capture slot {index} expired before guarded dispatch")
        robot.send_action(command)
        # Match the native record_loop's saved action and processor order.
        row = {**observation, **build_frame(dataset.features, action, prefix="action")}
        offset = len(rows)
        for key, storage in images.items():
            array = row.pop(key)
            if array.shape != shapes[key] or array.dtype != np.uint8:
                raise ValueError(f"capture image differs from declared uint8 RGB shape: {key}")
            np.copyto(storage[offset], array, casting="no")
        rows.append(row)
        captured.append(index)

    def worker():
        next_index = 0
        try:
            while True:
                job = jobs.get()
                boundary = visited if job is None else job[0]
                for i in range(next_index, boundary):
                    record_skip(i)
                if job is None:
                    return
                try:
                    capture(*job)
                    next_index = boundary + 1
                finally:
                    busy.release()
        except BaseException as exc:
            errors.append(exc)
            cancel.set()

    def schedule(stop):
        nonlocal grid, end, visited
        grid = now_ns()
        while visited < count and not cancel.is_set():
            if stop.is_set() or events.get("exit_early"):
                cancel.set()
                break
            stamp = now_ns()
            delay = scheduled(visited) - stamp
            if delay > 0:
                sleep(delay / NS)
                continue
            # Floor division of the absolute deadline gives a rational, drift-free grid.
            # Advance past expired slots in one step; the worker emits those skip rows.
            current = min(count - 1, ((stamp - grid + 1) * fps - 1) // NS)
            visited = current + 1
            if stamp < scheduled(visited) and busy.acquire(blocking=False):
                jobs.put((current, stamp))
        end = now_ns()

    thread = threading.Thread(target=worker, name="kedalion-record-io")
    thread.start()
    try:
        if clock_runner is None:
            schedule(threading.Event())
        else:
            clock_runner(schedule)
    except BaseException:
        cancel.set()
        raise
    finally:
        jobs.put(None)
        thread.join()
    if errors:
        raise errors[0]
    if events.get("exit_early"):
        events["exit_early"] = False
    if on_capture_end is not None:
        on_capture_end()

    def replay():
        # The clock and worker have returned. Now the stock writer can ingest the episode.
        replay_start = now_ns()
        hashes = []
        for offset, row in enumerate(rows):
            frames = {key: storage[offset] for key, storage in images.items()}
            hashes.append({key: hashlib.sha256(frame).hexdigest() for key, frame in frames.items()})
            dataset.add_frame({**row, **frames, "task": single_task})
        return CaptureReport(
            grid, end, count, captured, skipped, hashes, reserved, now_ns() - replay_start
        )

    return BufferedEpisode(replay) if defer_replay else replay()
