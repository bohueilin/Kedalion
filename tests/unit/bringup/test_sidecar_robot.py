import hashlib
import json
import logging

import numpy as np
import pytest

from kedalion.lerobot_adapters.sidecar_robot import (
    BUS_LOGGER,
    SidecarRobot,
    arm_buses,
    frame_hash,
    retry_counter,
)


def test_frame_hash_retry_counter_and_arm_buses(fake_bimanual):
    frame = np.arange(4 * 4 * 3, dtype=np.uint8).reshape(4, 4, 3)
    assert frame_hash(frame, 2) == hashlib.sha256(frame[::2, ::2].tobytes()).hexdigest()
    assert frame_hash(frame, 2) != frame_hash(frame, 1)
    counter = retry_counter()
    assert counter is retry_counter()  # attached once per process
    before = counter.failed
    logging.getLogger(BUS_LOGGER).debug("Failed to sync read 'Present_Position' on ids=[1]")
    assert counter.failed == before + 1
    assert sorted(arm_buses(fake_bimanual)) == ["left", "right"]


@pytest.fixture
def pair(tmp_path, fake_bimanual, step_clock):
    robot = SidecarRobot(fake_bimanual, 1, 2, ["Present_Temperature"], clock=step_clock)
    robot.open_sidecar(tmp_path / "episode_000000.jsonl", "record", 0)
    return fake_bimanual, robot


def lines(tmp_path):
    return [json.loads(x) for x in (tmp_path / "episode_000000.jsonl").read_text().splitlines()]


def test_one_tick_per_send_action_with_timing_and_cameras(tmp_path, pair):
    inner, robot = pair
    for k in range(3):
        inner.cameras["wrist_left"].latest_timestamp = 0.5 if k < 2 else 0.6
        robot.get_observation()
        robot.send_action({"left_shoulder_pan.pos": 1.0, "left_gripper.pos": 10.0})
    ticks = lines(tmp_path)
    assert [t["tick"] for t in ticks] == [0, 1, 2]
    assert ticks[0]["loop_period"] is None
    assert ticks[1]["loop_period"] == 5_000_000
    assert [t["cam_wrist_left_seq"] for t in ticks] == [1, 1, 2]
    assert ticks[2]["t_cam_wrist_left"] == 600_000_000
    assert ticks[0]["status_byte"]["left/gripper"] == 0
    assert ticks[0]["telemetry"]["Present_Temperature"]["right/shoulder_pan"] == 31
    assert ticks[1]["telemetry"] is None
    assert ticks[0]["t_send_end"] > ticks[0]["t_send_start"] > ticks[0]["t_bus_read_end"]


def test_note_records_pre_guard_action_and_clamp_keys(tmp_path, pair):
    _, robot = pair
    robot.get_observation()
    robot.note(raw={"left_shoulder_pan.pos": 9.0, "left_gripper.pos": 10.0}, flags=["SLEW_CLAMP"])
    robot.send_action({"left_shoulder_pan.pos": 5.0, "left_gripper.pos": 10.0})
    tick = lines(tmp_path)[0]
    assert tick["a_raw"]["left_shoulder_pan.pos"] == 9.0
    assert tick["a_clamped"]["left_shoulder_pan.pos"] == 5.0
    assert tick["clamped"] == ["left_shoulder_pan.pos"]
    assert tick["flags"] == ["SLEW_CLAMP"]


def test_failed_read_is_logged_then_reraised(tmp_path, pair):
    inner, robot = pair
    inner.obs_error = TimeoutError("frame older than 500 ms")
    with pytest.raises(TimeoutError):
        robot.get_observation()
    tick = lines(tmp_path)[0]
    assert tick["flags"] == ["READ_FAIL"]
    assert tick["read_error"].startswith("TimeoutError")


def test_telemetry_error_does_not_raise(tmp_path, pair):
    inner, robot = pair
    inner.left_arm.bus.fail = True
    robot.get_observation()
    robot.send_action({"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0})
    assert lines(tmp_path)[0]["status_byte"] == "ConnectionError: no status packet"


def test_sidecar_file_is_never_overwritten(tmp_path, pair):
    _, robot = pair
    robot.close_sidecar()
    with pytest.raises(FileExistsError):
        robot.open_sidecar(tmp_path / "episode_000000.jsonl", "record", 0)


def test_frame_hash_positions_snapshot_and_telemetry_log(tmp_path, pair):
    inner, robot = pair
    camera = inner.cameras["wrist_left"]
    camera.latest_timestamp, camera.latest_frame = 0.5, np.zeros((4, 4, 3), dtype=np.uint8)
    robot.get_observation()
    robot.send_action({"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0})
    tick = lines(tmp_path)[0]
    assert tick["cam_wrist_left_hash"] == hashlib.sha256(bytes(48)).hexdigest()
    assert tick["q_follower"] == {"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0}
    assert tick["t_cam_snapshot"] > tick["t_bus_read_end"]
    assert robot.telemetry_log[0][1]["Present_Temperature"]["left/gripper"] == 31


def test_failed_read_attempts_are_counted_per_arm(tmp_path, pair):
    inner, robot = pair
    inner.left_arm.bus.retries = 2
    for _ in range(2):
        robot.get_observation()
        robot.send_action({"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0})
    assert [t["read_retry_count"] for t in lines(tmp_path)] == [
        {"left": 2, "right": 0},
        {"left": 0, "right": 0},
    ]
