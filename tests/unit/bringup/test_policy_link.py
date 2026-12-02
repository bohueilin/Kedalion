import sys
import time
from unittest.mock import Mock

import pytest

from kedalion.bringup.policy_link import PolicyLink
from kedalion.bringup.rt_clock import Pacer, clocked, mach_units

STUB = "kedalion.bringup.policy_link:hold_still"
TARGET = {"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0}


def wait_for(link):
    deadline = time.monotonic() + 30.0  # generous: a spawned interpreter on a loaded CI runner
    while time.monotonic() < deadline:
        delivery = link.take()
        if delivery is not None:
            return delivery
        time.sleep(0.005)
    raise AssertionError("no reply from the policy process")


def test_the_policy_process_answers_without_blocking_the_caller():
    link = PolicyLink(STUB, {"target": TARGET, "n_action_steps": 3})
    try:
        assert link.wait_ready(timeout_s=60.0) == {"policy": "hold_still", "n_action_steps": 3}
        assert link.request(7, {"obs": 1}) and not link.request(8, {})  # one request in flight
        delivery = wait_for(link)
        assert (delivery.tick, delivery.actions) == (7, [TARGET] * 3)
        assert not link.in_flight and link.call({}) == [TARGET] * 3
    finally:
        link.close()


def test_an_injected_stall_delays_the_reply_and_a_killed_process_stops_replying():
    link = PolicyLink(STUB, {"target": TARGET, "n_action_steps": 2})
    try:
        link.wait_ready(timeout_s=60.0)
        assert link.request(1, {}, stall_s=0.3)
        assert link.take() is None  # the stall runs in the policy process, not here
        delivery = wait_for(link)
        assert delivery.t_end_ns - delivery.t_start_ns >= 300_000_000
        link.kill()  # Table 8e row 7
        assert not link.alive and not link.request(2, {}) and link.call({}) is None
    finally:
        link.close()


def test_a_policy_that_fails_to_load_is_never_ready():
    link = PolicyLink("kedalion.bringup.policy_link:no_such_policy", {})
    try:
        with pytest.raises(RuntimeError, match="exited before it was ready"):
            link.wait_ready(timeout_s=60.0)
    finally:
        link.close()


def test_the_actuation_clock_runs_on_its_own_thread_and_paces_with_blocking_waits():
    assert mach_units(1 / 30, 125, 3) == 800_000  # Apple silicon timebase: 125/3 ns per unit
    settings = {"period_s": 1 / 30, "computation_s": 0.002, "constraint_s": 0.005}
    result, granted = clocked(lambda stop: "ran", **settings, switch_interval_s=5e-4)
    assert result == "ran" and granted is (sys.platform == "darwin")

    def fails(stop):
        raise ValueError("raised on the clock thread")

    with pytest.raises(ValueError, match="clock thread"):
        clocked(fails, **settings, switch_interval_s=5e-4)
    now, slept = [0], []
    pacer = Pacer(10, clock=lambda: now[0], sleep=slept.append)
    now[0] = 4
    pacer.wait()  # 6 ns of the slot left
    now[0] = 25
    pacer.wait()  # late: no sleep, the next slot starts at once
    assert slept == [pytest.approx(6e-9)]


def test_a_probe_chunk_replaces_the_policy_output_for_one_request():
    link = PolicyLink(STUB, {"target": TARGET, "n_action_steps": 2})
    try:
        link.wait_ready(timeout_s=60.0)
        probe = [{"left_shoulder_pan.pos": 5.0, "left_gripper.pos": 10.0}] * 2
        assert link.request(4, {}, probe=probe)  # Table 8e row 3: emitted on command
        assert wait_for(link).actions == probe
        assert link.request(5, {}) and wait_for(link).actions == [TARGET] * 2  # back to the policy
    finally:
        link.close()


def test_ready_wait_defaults_to_native_checkpoint_loading_budget():
    link = PolicyLink.__new__(PolicyLink)
    link._replies = Mock()
    link._replies.poll.return_value = False
    with pytest.raises(TimeoutError, match="did not report ready"):
        link.wait_ready()
    link._replies.poll.assert_called_once_with(120.0)


def test_close_releases_both_pipes_when_kill_and_first_close_fail():
    link = PolicyLink.__new__(PolicyLink)
    link.kill = Mock(side_effect=OSError("kill failed"))
    link._requests, link._replies = Mock(), Mock()
    link._requests.close.side_effect = OSError("request close failed")
    with pytest.raises(OSError, match="kill failed") as exc:
        link.close()
    link._requests.close.assert_called_once()
    link._replies.close.assert_called_once()
    assert "request close failed" in str(exc.value.__notes__)


def test_policy_ignoring_kill_times_out_and_closes_owned_pipes():
    link = PolicyLink.__new__(PolicyLink)
    link._process, link._requests, link._replies = Mock(), Mock(), Mock()
    link._process.is_alive.return_value = True
    with pytest.raises(TimeoutError, match="policy process"):
        link.close()
    link._process.kill.assert_called_once()
    link._process.join.assert_called_once_with(2.0)
    link._requests.close.assert_called_once()
    link._replies.close.assert_called_once()
