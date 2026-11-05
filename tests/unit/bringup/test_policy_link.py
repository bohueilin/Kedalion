import time

import pytest

from kedalion.bringup.policy_link import PolicyLink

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
