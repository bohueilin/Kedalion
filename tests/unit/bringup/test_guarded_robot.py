import math
from pathlib import Path

import pytest

from kedalion.bringup.limits import caps_for_mode
from kedalion.bringup.liveness_ticks import liveness_tick
from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
from kedalion.safety.liveness import LivenessConfig, LivenessMonitor, Reaction

REPO = Path(__file__).resolve().parents[3]
LIMITS = REPO / "configs/safety/limits.yaml"
KEYS = ["left_shoulder_pan.pos", "left_gripper.pos"]


def test_caps_for_mode():
    assert caps_for_mode(LIMITS, "AUTONOMOUS", KEYS) == {
        "left_shoulder_pan.pos": 3.0,
        "left_gripper.pos": 5.0,
    }
    with pytest.raises(KeyError):
        caps_for_mode(LIMITS, "SPRINT", KEYS)


@pytest.fixture
def guarded(fake_bimanual):
    robot = GuardedRobot(fake_bimanual, caps_for_mode(LIMITS, "AUTONOMOUS", KEYS))
    robot.get_observation()
    return fake_bimanual, robot


def test_clamps_against_last_applied_target(guarded):
    inner, robot = guarded
    robot.send_action({"left_shoulder_pan.pos": 10.0, "left_gripper.pos": 10.0})
    robot.send_action({"left_shoulder_pan.pos": 10.0, "left_gripper.pos": 10.0})
    assert [s["left_shoulder_pan.pos"] for s in inner.sent] == [3.0, 6.0]


def test_cage_hold_latches_last_applied_target(fake_bimanual):
    responses = iter(["OK", "HOLD", "OK"])
    robot = GuardedRobot(
        fake_bimanual, {"left_shoulder_pan.pos": 3.0}, cage_check=lambda target: next(responses)
    )
    robot.get_observation()
    for _ in range(3):
        robot.send_action({"left_shoulder_pan.pos": 30.0})
    assert [s["left_shoulder_pan.pos"] for s in fake_bimanual.sent] == [3.0, 3.0, 3.0]
    assert robot.hold_reason == "CAGE_HIT"


def test_cage_slow_halves_the_cap(fake_bimanual):
    robot = GuardedRobot(
        fake_bimanual, {"left_shoulder_pan.pos": 3.0}, cage_check=lambda target: "SLOW"
    )
    robot.get_observation()
    robot.send_action({"left_shoulder_pan.pos": 30.0})
    assert fake_bimanual.sent[-1]["left_shoulder_pan.pos"] == 1.5


def test_read_timeout_becomes_hold_not_exception(guarded):
    inner, robot = guarded
    robot.send_action({"left_shoulder_pan.pos": 2.0, "left_gripper.pos": 10.0})
    inner.obs_error = TimeoutError("frame older than 500 ms")
    assert robot.get_observation() == {"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0}
    robot.send_action({"left_shoulder_pan.pos": 9.0, "left_gripper.pos": 0.0})
    assert inner.sent[-1] == {"left_shoulder_pan.pos": 2.0, "left_gripper.pos": 10.0}
    assert robot.hold_reason == "FRAME_STALE"


def test_first_read_failure_still_raises(fake_bimanual):
    fake_bimanual.obs_error = ConnectionError("bus gone")
    with pytest.raises(ConnectionError):
        GuardedRobot(fake_bimanual, {}).get_observation()


def test_enable_release_and_liveness_hold(fake_bimanual):
    held = {"on": True}
    robot = GuardedRobot(
        fake_bimanual, {"left_shoulder_pan.pos": 3.0}, enable_input=lambda: held["on"]
    )
    robot.get_observation()
    robot.send_action({"left_shoulder_pan.pos": 3.0})
    held["on"] = False
    robot.send_action({"left_shoulder_pan.pos": 6.0})
    assert fake_bimanual.sent[-1]["left_shoulder_pan.pos"] == 3.0
    assert robot.hold_reason == "ENABLE_RELEASED"

    class Liveness:
        def observe(self, tick):
            return "HOLD"

    fake_bimanual.last_tick = {"t_loop_start": 0, "t_send_end": 1, "read_error": None}
    other = GuardedRobot(fake_bimanual, {}, liveness=Liveness())
    other.get_observation()
    assert other.hold_reason == "LIVENESS_HOLD"


def test_liveness_tick_feeds_the_g5_monitor():
    raw = {
        "t_loop_start": 0,
        "t_send_end": 40_000_000,
        "read_error": None,
        "status_byte": "ConnectionError: no status packet",
        "t_cam_wrist_left": 0,
        "t_cam_overhead": None,
        "t_cam_snapshot": 200_000_000,
    }
    tick = liveness_tick(raw, slot_ns=33_333_333)
    assert tick.motors_absent == frozenset({"bus"})
    assert tick.overrun
    assert tick.camera_age_s["wrist_left"] == pytest.approx(0.2)
    assert math.isinf(tick.camera_age_s["overhead"])
    monitor = LivenessMonitor(LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml"))
    assert monitor.observe(tick) is Reaction.FAULT
