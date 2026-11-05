"""Fixtures: hardware-free stand-ins for lerobot's robot, bus and camera surfaces."""

import logging
import threading

import pytest

MOTORS = ["shoulder_pan", "gripper"]


class FakeBus:
    def __init__(self):
        self.fail = False
        self.retries = 0  # failed attempts the next read logs, as lerobot does at DEBUG
        self.writes = []

    def sync_read(self, register, motors=None, *, normalize=True, num_retry=0):
        for n_try in range(self.retries):
            logging.getLogger("lerobot.motors.motors_bus").debug(
                f"Failed to sync read @addr=65 (length=1) on motor_ids=[1, 6] ({n_try=}): timeout"
            )
        self.retries = 0
        if self.fail:
            raise ConnectionError("no status packet")
        return {
            m: {"Status": 0, "Present_Temperature": 31, "Present_Voltage": 121}[register]
            for m in MOTORS
        }


class FakeCamera:
    def __init__(self):
        self.frame_lock = threading.Lock()
        self.latest_timestamp = None
        self.latest_frame = None


class FakeArm:
    def __init__(self):
        self.bus = FakeBus()


class FakeBimanual:
    name = "bi_so_follower"
    is_connected = True
    is_calibrated = True

    def __init__(self):
        self.observation_features = {"left_shoulder_pan.pos": float}
        self.action_features = {"left_shoulder_pan.pos": float, "left_gripper.pos": float}
        self.left_arm, self.right_arm = FakeArm(), FakeArm()
        self.cameras = {"wrist_left": FakeCamera()}
        self.positions = {"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0}
        self.sent = []
        self.obs_error = None

    def get_observation(self):
        if self.obs_error:
            raise self.obs_error
        return dict(self.positions)

    def send_action(self, action):
        self.sent.append(dict(action))
        return dict(action)


class StepClock:
    def __init__(self, step_ns=1_000_000):
        self.now, self.step = 0, step_ns

    def __call__(self):
        self.now += self.step
        return self.now


@pytest.fixture
def fake_bimanual():
    return FakeBimanual()


@pytest.fixture
def step_clock():
    return StepClock()
