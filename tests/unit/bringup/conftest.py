"""Fixtures: hardware-free stand-ins for lerobot's robot, bus and camera surfaces."""

import logging
import threading

import pytest

from kedalion.bringup.policy_link import Delivery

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


class TickClock:
    """Fake time.perf_counter_ns of the decoupled loop: tick() advances one control period."""

    def __init__(self, slot_ns):
        self.now, self.slot = 0, slot_ns

    def __call__(self):
        return self.now

    def tick(self):
        self.now += self.slot


class FakePolicyLink:
    """The policy process as PolicyFeed sees it: each reply arrives stall_s after its request."""

    def __init__(self, clock, target, n_action_steps=25):
        self.clock, self.target, self.n = clock, target, n_action_steps
        self.pending, self.alive, self.requests = None, True, []

    @property
    def in_flight(self):
        return self.pending is not None

    def request(self, tick, payload, stall_s=0.0, probe=None):
        if self.pending is not None or not self.alive:
            return False
        self.pending = (self.clock.now + round(stall_s * 1e9), tick, probe)
        self.requests.append(tick)
        return True

    def take(self):
        if self.pending is None or not self.alive or self.clock.now < self.pending[0]:
            return None
        due, tick, probe = self.pending
        self.pending = None
        actions = probe if probe is not None else [dict(self.target) for _ in range(self.n)]
        return Delivery(tick, [dict(a) for a in actions], due, due)

    def kill(self):
        self.alive = False

    def close(self):
        self.alive = False


@pytest.fixture
def policy_fakes():
    """(TickClock, FakePolicyLink) for tests of the decoupled policy loop."""
    return TickClock, FakePolicyLink


@pytest.fixture
def hw_packet():
    """Human-issued authorization fixture; no hardware or real operator identity."""
    return {
        "session_id": "sess-1",
        "authorization": {
            "kind": "HW_SESSION",
            "issued_by": "Owner",
            "operator": "Operator",
            "supervising_human": "R. Roe",
            "issued_at": "2026-01-01T00:00:00Z",
            "expires_at": "2099-01-02T00:00:00Z",
            "task": "task1-portafilter-replica",
            "ic_set": [f"ic-{k:02d}" for k in range(20)],
            "checkpoint_digest": "c" * 64,
        },
        "env": {"python": "fixture", "lerobot": "0.6.1", "torch": "fixture"},
        "hardware_snapshot": {"configs": {}, "operator": "Operator", "supervising_human": "R. Roe"},
    }
