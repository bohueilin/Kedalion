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


def test_status_uses_the_one_hz_telemetry_cadence(fake_bimanual):
    robot = SidecarRobot(fake_bimanual, 30, 30, ["Present_Temperature"])
    for tick in range(31):
        robot.get_observation()
        robot.send_action(fake_bimanual.positions)
        assert (robot.last_tick["status_byte"] is not None) == (tick % 30 == 0)
        assert (robot.last_tick["telemetry"] is not None) == (tick % 30 == 0)


@pytest.mark.parametrize("failures", [1, 2])
@pytest.mark.parametrize("late_register", ["Status", "Present_Temperature"])
def test_status_late_reply_retries_once_before_bus_loss(
    tmp_path, fake_bimanual, failures, late_register
):
    from kedalion.safety.states import State
    from tests.unit.bringup.conftest import FakeBus
    from tests.unit.bringup.test_guarded_supervision import session

    class LateStatus(FakeBus):
        attempts = 0

        def sync_read(self, register, motors=None, *, normalize=True, num_retry=0):
            if register == late_register:
                for _ in range(num_retry + 1):
                    self.attempts += 1
                    if self.attempts > failures:
                        return super().sync_read(register, motors, normalize=normalize)
                    logging.getLogger(BUS_LOGGER).debug("Failed to sync read: late Status reply")
                raise ConnectionError("late Status reply")
            return super().sync_read(register, motors, normalize=normalize)

    bus = LateStatus()
    fake_bimanual.left_arm.bus = bus
    side = SidecarRobot(fake_bimanual, 30, 30, ["Present_Temperature"])
    robot, machine, _ = session(tmp_path, side)
    assert bus.attempts == 2
    assert robot.bus_lost == (failures == 2)
    assert (machine.state is State.HOLD) == (failures == 2)
    robot.send_action(fake_bimanual.positions)
    assert side.last_tick["read_retry_count"]["left"] == failures


class PacketBus:
    """GroupSyncRead-shaped fake: comm success ignores the returned motor error byte."""

    def __init__(self):
        from types import SimpleNamespace

        self.motors = {"shoulder_pan": SimpleNamespace(id=1), "gripper": SimpleNamespace(id=6)}
        self.packet_handler = SimpleNamespace(readRx=self.read_rx)
        self.error = 0
        self.calls = []
        self.reading = None

    def read_rx(self, port, motor_id, length):
        error = self.error if self.reading == "Present_Position" and motor_id == 1 else 0
        return [0] * length, 0, error

    def sync_read(self, register, motors=None, *, normalize=True, num_retry=0):
        self.calls.append(register)
        self.reading = register
        for motor in self.motors.values():
            _, comm, _ = self.packet_handler.readRx(None, motor.id, 2)
            assert comm == 0  # SDK GroupSyncRead discards the third return value.
        value = {"Status": 0, "Present_Position": 0, "Present_Temperature": 31}[register]
        return dict.fromkeys(self.motors, value)


def packet_buses(inner):
    buses = [PacketBus(), PacketBus()]
    inner.left_arm.bus, inner.right_arm.bus = buses
    original = inner.get_observation

    def observe():
        for bus in buses:
            bus.sync_read("Present_Position", num_retry=1)
        return original()

    inner.get_observation = observe
    return buses


@pytest.mark.parametrize("error, expected", [(2, "HOLD"), (8, "FAULT_LATCHED"), (32, "PARKING")])
def test_reply_packet_error_is_captured_and_reacted_to_between_status_polls(
    tmp_path, fake_bimanual, error, expected
):
    from tests.unit.bringup.test_guarded_supervision import session

    buses = packet_buses(fake_bimanual)
    originals = [b.packet_handler.readRx for b in buses]
    side = SidecarRobot(fake_bimanual, 30, 30, ["Present_Temperature"])
    robot, machine, _ = session(tmp_path, side)
    robot.send_action(fake_bimanual.positions)
    buses[0].error = error
    before = [len(b.calls) for b in buses]
    robot.get_observation()
    assert side.pending_tick["status_byte"] is None
    assert side.pending_tick["packet_error"] == {
        "left/shoulder_pan": error,
        "left/gripper": 0,
        "right/shoulder_pan": 0,
        "right/gripper": 0,
    }
    assert machine.state.value == expected
    assert [len(b.calls) - n for b, n in zip(buses, before, strict=True)] == [1, 1]
    assert [b.packet_handler.readRx for b in buses] == originals
    robot.send_action(fake_bimanual.positions)
    buses[0].error = 0
    robot.get_observation()
    assert not any(side.pending_tick["packet_error"].values())


def test_packet_hook_restores_readrx_when_sync_read_raises(fake_bimanual):
    buses = packet_buses(fake_bimanual)
    original = buses[0].packet_handler.readRx

    def failing(*args, **kwargs):
        buses[0].packet_handler.readRx(None, 1, 2)
        raise ConnectionError("partial replies exhausted both attempts")

    buses[0].sync_read = failing
    robot = SidecarRobot(fake_bimanual, 30, 30, ["Present_Temperature"])
    with pytest.raises(ConnectionError):
        robot.get_observation()
    assert buses[0].packet_handler.readRx == original
    assert robot.last_tick["packet_error"] == {"left/shoulder_pan": 0}


def test_status_interval_is_honoured_without_extra_telemetry(fake_bimanual):
    robot = SidecarRobot(fake_bimanual, 2, 3, ["Present_Temperature"])
    for tick in range(7):
        robot.get_observation()
        robot.send_action(fake_bimanual.positions)
        assert (robot.last_tick["status_byte"] is not None) == (tick % 2 == 0)
        assert (robot.last_tick["telemetry"] is not None) == (tick % 3 == 0)


@pytest.mark.parametrize("failed_register", ["Status", "Present_Temperature", "Present_Position"])
def test_first_failed_read_skips_remaining_telemetry_and_adds_no_more_timeouts(
    fake_bimanual, failed_register
):
    calls = []
    for arm, bus in arm_buses(fake_bimanual).items():
        original = bus.sync_read

        def read(register, *args, _arm=arm, _original=original, **kwargs):
            calls.append((_arm, register, kwargs.get("num_retry", 0)))
            if register == failed_register:
                raise ConnectionError("packet timeout after one retry")
            return _original(register, *args, **kwargs)

        bus.sync_read = read
    if failed_register == "Present_Position":
        fake_bimanual.get_observation = lambda: fake_bimanual.left_arm.bus.sync_read(
            "Present_Position", num_retry=1
        )
    side = SidecarRobot(fake_bimanual, 30, 30, ["Present_Temperature", "Present_Voltage"])
    if failed_register == "Present_Position":
        with pytest.raises(ConnectionError):
            side.get_observation()
        tick = side.last_tick
    else:
        side.get_observation()
        tick = side.pending_tick
    assert calls[-1] == ("left", failed_register, 1)
    assert all(isinstance(v, str) for v in tick["telemetry"].values())


def test_packet_error_from_partial_attempt_survives_clean_retry(fake_bimanual):
    buses = packet_buses(fake_bimanual)
    bus = buses[0]
    original = bus.sync_read

    def retry(register, *args, **kwargs):
        if register == "Present_Position":
            bus.reading = register
            bus.error = 2
            bus.packet_handler.readRx(None, 1, 2)  # motor 1 replied; motor 6 then times out
            logging.getLogger(BUS_LOGGER).debug("Failed to sync read: partial response timeout")
            bus.error = 0
        return original(register, *args, **kwargs)

    bus.sync_read = retry
    side = SidecarRobot(fake_bimanual, 30, 30, ["Present_Temperature"])
    side.get_observation()
    side.send_action(fake_bimanual.positions)
    assert side.last_tick["packet_error"]["left/shoulder_pan"] == 2
    assert side.last_tick["read_retry_count"]["left"] == 1


def test_per_camera_hash_runs_track_sampled_content_and_reset_across_gaps_and_episodes(
    tmp_path, fake_bimanual, step_clock
):
    from kedalion.sim.fake_devices import FakeCamera

    left = fake_bimanual.cameras["wrist_left"]
    right = fake_bimanual.cameras["wrist_right"] = FakeCamera()
    side = SidecarRobot(fake_bimanual, 30, 30, [], clock=step_clock, frame_hash_stride=2)
    side.open_sidecar(tmp_path / "rollout_000000.jsonl", "rollout", 0)
    image = np.zeros((4, 4, 3), dtype=np.uint8)
    unsampled = image.copy()
    unsampled[1, 1] = 255
    for tick, frame in enumerate([image, unsampled, None, image, image + 1, image + 1]):
        left.latest_frame = frame
        left.latest_timestamp = None if frame is None else tick / 30
        right.latest_frame, right.latest_timestamp = image + tick, tick / 30
        side.get_observation()
        side.send_action(fake_bimanual.positions)
    side.close_sidecar()
    rows = [
        json.loads(line) for line in (tmp_path / "rollout_000000.jsonl").read_bytes().splitlines()
    ]
    assert [r["cam_wrist_left_identical_hash_run"] for r in rows] == [1, 2, 0, 1, 1, 2]
    assert [r["cam_wrist_right_identical_hash_run"] for r in rows] == [1] * 6
    assert all(r["flags"] == [] for r in rows)
    side.open_sidecar(tmp_path / "rollout_000001.jsonl", "rollout", 1)
    side.get_observation()
    side.send_action(fake_bimanual.positions)
    side.close_sidecar()
    assert side.last_tick["cam_wrist_left_identical_hash_run"] == 1


def test_record_slot_clock_keeps_skips_out_of_frame_ordinals(tmp_path, fake_bimanual, step_clock):
    path = tmp_path / "capture.jsonl"
    sidecar = SidecarRobot(fake_bimanual, 30, 30, [], clock=step_clock)
    sidecar.open_sidecar(path, "record", 2)
    sidecar.start_capture(fps=30, fixed_grid=False)
    sidecar.get_observation()
    sidecar.send_action(dict(fake_bimanual.positions))
    step_clock.now += 102_000_000
    sidecar.get_observation()
    sidecar.send_action(dict(fake_bimanual.positions))
    timings = sidecar.finish_capture()
    sidecar.close_sidecar()

    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert [r["slot_index"] for r in rows] == [0, 1, 2, 3]
    assert [r.get("tick") for r in rows] == [0, None, None, 1]
    assert [r.get("kind") for r in rows] == [None, "capture_skip", "capture_skip", None]
    assert rows[-1]["scheduled_ns"] - rows[0]["scheduled_ns"] == 100_000_000
    assert rows[-1]["tick_start_ns"] > rows[-1]["scheduled_ns"]
    assert rows[0]["t_bus_read_end"] >= rows[0]["tick_start_ns"]
    assert "t_cam_wrist_left" in rows[0] and "cam_wrist_left_seq" in rows[0]
    assert [row["slot_index"] for row in timings] == [0, 1, 2, 3]
