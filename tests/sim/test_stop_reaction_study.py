from pathlib import Path

import pytest

from kedalion.safety.states import State
from kedalion.sim.stop_reaction_study import case, fixture

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("arm", ["left", "right"])
def test_single_bus_loss_holds_both_arms(arm):
    s = fixture(ROOT, "control", 24)
    for _ in range(5):
        s.feed.step(s.robot)
        s.clock.advance()
    previous = dict(s.follower.positions)
    writes = len(s.follower.sent)
    bus = getattr(s.follower, f"{arm}_arm").bus
    observe = s.follower.get_observation

    def observe_buses():
        bus.sync_read("Status")
        return observe()

    s.follower.get_observation = observe_buses
    bus.fail = True
    for _ in range(2):
        s.feed.step(s.robot)
        s.clock.advance()
    assert s.supervisor.state is State.HOLD
    assert len(s.follower.sent) == writes
    assert s.follower.positions == previous
    assert all(any(k.startswith(side + "_") for k in previous) for side in ("left", "right"))


@pytest.mark.parametrize(
    "scene,latches",
    [
        ("one_frozen", False),
        ("stationary", False),
        ("all_frozen", True),
        ("static_scene_moving", True),
    ],
)
def test_freeze_requires_all_views_and_commanded_motion(scene, latches):
    outcome = case(ROOT, "freeze", scene, 24, True, 36)
    assert (outcome["latch"] is not None) == latches
    if latches:
        assert outcome["changed_from_latch"] == 0


def test_exit_discards_queued_future_commands():
    result = case(ROOT, "exit", "policy_death", 24, True, 28)
    assert result["latch"]["tick"] == 24
    assert result["latch"]["discarded"] > 0
    assert result["changed_from_latch"] == 0


def test_expiry_uses_oldest_contributing_source():
    result = case(ROOT, "expiry", "policy_stall", 24, True, 60)
    row = result["rows"][result["latch"]["tick"]]
    assert row["age"] > 20
    assert row["pending"] == 0
