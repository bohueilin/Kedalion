"""Fixtures: hardware-free stand-ins for lerobot's robot, bus and camera surfaces."""

from types import SimpleNamespace

import pytest

from kedalion.bringup import storage
from kedalion.bringup.policy_link import Delivery
from kedalion.sim.fake_devices import FakeBimanual
from kedalion.sim.fake_devices import FakeBus as FakeBus


@pytest.fixture(autouse=True)
def ample_disk(monkeypatch):
    """Report 1 TB free, so results never depend on the disk of the computer running the tests.

    Tests of the capture-space refusal set their own figure over this one."""
    monkeypatch.setattr(storage.shutil, "disk_usage", lambda _: SimpleNamespace(free=10**12))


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
