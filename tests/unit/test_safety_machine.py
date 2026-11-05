import json
from pathlib import Path

import pytest

from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.safety.machine import (
    ARMED_GUARDS,
    FAULT_CLEARED,
    READY_GUARDS,
    TRANSITIONS,
    GuardFailed,
    IllegalTransition,
    SupervisorMachine,
)
from kedalion.safety.states import EVENT_OWNER, Event, Owner, State

ALL_READY = dict.fromkeys(READY_GUARDS, True)
OP, SUP, HW = Owner.OPERATOR, Owner.SUPERVISOR, Owner.HARDWARE
LOG_KEYS = {
    "sequence",
    "t_mono_ns",
    "t_wall",
    "from",
    "to",
    "event",
    "owner",
    "accepted",
    "guard_results",
    "reason_code",
    "reaction_class",
    "previous_hash",
    "current_hash",
}


def fixed_clock_machine(
    state: State = State.IDLE, log_path: Path | None = None
) -> SupervisorMachine:
    ticks = iter(range(1_000, 10**9, 1_000))
    return SupervisorMachine(
        state,
        log_path,
        mono_ns=lambda: next(ticks),
        wall=lambda: "2026-01-01T00:00:00.000000+00:00",
    )


def test_teleop_session_round_trip() -> None:
    m = fixed_clock_machine()
    m.fire(Event.ARM, OP, ALL_READY)
    m.fire(Event.START_TELEOP, OP, {})
    record = m.fire(Event.END_SESSION, OP, ALL_READY)
    assert m.state is State.READY
    assert (record.source, record.target, record.accepted) == (
        State.TELEOP_RECORD,
        State.READY,
        True,
    )


def test_missing_guard_counts_as_false_and_state_is_unchanged() -> None:
    m = fixed_clock_machine()
    guards = dict(ALL_READY)
    del guards["ports_bound"]
    with pytest.raises(GuardFailed, match="ports_bound") as info:
        m.fire(Event.ARM, OP, guards)
    assert m.state is State.IDLE
    assert info.value.record.accepted is False
    assert info.value.record.guard_results["ports_bound"] is False


def test_arm_auto_needs_all_eight_table_8d_guards() -> None:
    assert len(ARMED_GUARDS) == 8
    m = fixed_clock_machine(State.READY)
    for missing in sorted(ARMED_GUARDS):
        guards = dict.fromkeys(ARMED_GUARDS - {missing}, True)
        with pytest.raises(GuardFailed, match=missing):
            m.fire(Event.ARM_AUTO, OP, guards)
    m.fire(Event.ARM_AUTO, OP, dict.fromkeys(ARMED_GUARDS, True))
    assert m.state is State.ARMED


def test_wrong_owner_is_refused() -> None:
    m = fixed_clock_machine(State.TELEOP_RECORD)
    with pytest.raises(IllegalTransition, match="owned by operator"):
        m.fire(Event.STOP, SUP, {})
    assert m.state is State.TELEOP_RECORD


def test_policy_cannot_fire_anything() -> None:
    m = fixed_clock_machine(State.AUTONOMOUS_SUPERVISED)
    with pytest.raises(ValueError, match="policy"):
        m.fire(Event.STOP, "policy", {})


def test_every_missing_edge_is_refused() -> None:
    for state in State:
        for event in Event:
            if (state, event) in TRANSITIONS:
                continue
            m = fixed_clock_machine(state)
            with pytest.raises(IllegalTransition):
                m.fire(event, EVENT_OWNER[event], {})
            assert m.state is state


def test_fault_latched_never_auto_clears() -> None:
    m = fixed_clock_machine(State.HOLD)
    m.fire(Event.LATCH_FAULT, SUP, {}, reason_code="READ_FAIL:gripper", reaction_class="A")
    assert m.state is State.FAULT_LATCHED
    for event in (Event.COUNTER_CLEAR, Event.GUARDS_PASS, Event.AT_REST, Event.ARM):
        with pytest.raises(IllegalTransition):
            m.fire(event, EVENT_OWNER[event], {})
    with pytest.raises(GuardFailed, match=FAULT_CLEARED):
        m.fire(Event.ACK, OP, ALL_READY)
    assert m.state is State.FAULT_LATCHED
    m.fire(Event.ACK, OP, {**ALL_READY, FAULT_CLEARED: True})
    assert m.state is State.READY


def test_fault_latched_ack_fault_enters_recovery_then_guards_pass_to_ready() -> None:
    m = fixed_clock_machine(State.FAULT_LATCHED)
    m.fire(Event.ACK_FAULT, OP, {})
    with pytest.raises(GuardFailed):
        m.fire(Event.GUARDS_PASS, OP, {})
    m.fire(Event.GUARDS_PASS, OP, ALL_READY)
    assert m.state is State.READY


@pytest.mark.parametrize("source", [State.TELEOP_RECORD, State.SHADOW])
def test_end_session_rechecks_every_ready_guard(source: State) -> None:
    m = fixed_clock_machine(source)
    for missing in sorted(READY_GUARDS):
        guards = dict.fromkeys(READY_GUARDS - {missing}, True)
        with pytest.raises(GuardFailed, match=missing) as refused:
            m.fire(Event.END_SESSION, OP, guards)
        assert m.state is source
        assert refused.value.record.accepted is False
        assert refused.value.record.guard_results[missing] is False
    record = m.fire(Event.END_SESSION, OP, ALL_READY)
    assert m.state is State.READY
    assert record.accepted is True
    assert dict(record.guard_results) == ALL_READY


def test_e_stop_exit_needs_physical_release_then_ack() -> None:
    m = fixed_clock_machine(State.AUTONOMOUS_SUPERVISED)
    m.fire(Event.ESTOP_PRESSED, HW, {})
    with pytest.raises(GuardFailed, match="physical_release_recorded"):
        m.fire(Event.ACK, OP, {})
    m.fire(Event.PHYSICAL_RELEASE, OP, {})
    m.fire(Event.ACK, OP, {})
    assert m.state is State.IDLE


def test_a_new_hardware_event_cancels_a_recorded_release() -> None:
    m = fixed_clock_machine(State.READY)
    m.fire(Event.USB_GONE, HW, {})
    m.fire(Event.PHYSICAL_RELEASE, OP, {})
    m.fire(Event.ESTOP_PRESSED, HW, {})
    with pytest.raises(GuardFailed):
        m.fire(Event.ACK, OP, {})
    assert m.state is State.E_STOP_ACTIVE


def test_caller_cannot_supply_the_release_guard() -> None:
    m = fixed_clock_machine(State.E_STOP_ACTIVE)
    with pytest.raises(ValueError, match="computed by the machine"):
        m.fire(Event.ACK, OP, {"physical_release_recorded": True})


def test_e_stop_active_cannot_jump_to_ready() -> None:
    m = fixed_clock_machine(State.E_STOP_ACTIVE)
    with pytest.raises(IllegalTransition):
        m.fire(Event.ARM, OP, ALL_READY)


def test_can_fire_reports_edges_without_logging() -> None:
    m = fixed_clock_machine(State.READY)
    assert m.can_fire(Event.FAULT)
    assert not m.can_fire(Event.CLASS_A_FAULT)
    assert m.records == []


def test_every_call_appends_one_canonical_chained_line(tmp_path: Path) -> None:
    log = tmp_path / "transitions.jsonl"
    m = fixed_clock_machine(log_path=log)
    m.fire(Event.ARM, OP, ALL_READY)
    with pytest.raises(IllegalTransition):
        m.fire(Event.START_AUTO, OP, {})
    m.fire(Event.START_TELEOP, OP, {})
    lines = log.read_bytes().splitlines()
    assert len(lines) == len(m.records) == 3
    previous = "0" * 64
    for index, line in enumerate(lines):
        row = json.loads(line)
        assert set(row) == LOG_KEYS
        assert canonical_json_bytes(row) == line
        assert row["sequence"] == index
        assert row["previous_hash"] == previous
        previous = row["current_hash"]
    assert [json.loads(x)["accepted"] for x in lines] == [True, False, True]


def test_first_record_digest_is_pinned() -> None:
    m = fixed_clock_machine()
    record = m.fire(Event.ARM, OP, ALL_READY)
    assert record.current_hash == "c2463b4358df6d979ddbcb1895b01672739b8df31ce36c1b9b5df5a67b6ee738"


def test_existing_log_is_never_appended_to(tmp_path: Path) -> None:
    log = tmp_path / "transitions.jsonl"
    log.write_bytes(b'{"sequence":0}\n')
    with pytest.raises(FileExistsError):
        SupervisorMachine(log_path=log)
