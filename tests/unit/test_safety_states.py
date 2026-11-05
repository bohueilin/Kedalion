import pytest

from kedalion.safety.states import EVENT_OWNER, Event, Owner, Signal, State, by_priority

DESIGN_STATES = {
    "IDLE",
    "READY",
    "TELEOP_RECORD",
    "SHADOW",
    "ARMED",
    "AUTONOMOUS_SUPERVISED",
    "SOFT_CLAMP_WARNING",
    "HOLD",
    "FAULT_LATCHED",
    "RECOVERY",
    "PARKING",
    "PARKED",
    "E_STOP_ACTIVE",
}


def owned_by(owner: Owner) -> set[str]:
    return {event.value for event, who in EVENT_OWNER.items() if who is owner}


def test_thirteen_states_named_as_in_design() -> None:
    assert len(State) == 13
    assert {state.value for state in State} == DESIGN_STATES


def test_hardware_owns_only_the_three_hardware_events() -> None:
    assert owned_by(Owner.HARDWARE) == {"ESTOP_PRESSED", "POWER_LOST", "USB_GONE"}


def test_supervisor_owns_classes_timers_and_derived_events() -> None:
    assert owned_by(Owner.SUPERVISOR) == {
        "CLASS_A_FAULT",
        "CLASS_B_FAULT",
        "FAULT",
        "CLAMP_SATURATED",
        "LATCH_FAULT",
        "T_HOLD_60s",
        "TIMEOUT_10s",
        "AT_REST",
        "CLAMP_COUNTER",
        "COUNTER_CLEAR",
    }


def test_operator_owns_the_operator_events_of_design_3_10() -> None:
    assert owned_by(Owner.OPERATOR) == {
        "ARM",
        "ARM_AUTO",
        "START_TELEOP",
        "START_SHADOW",
        "START_AUTO",
        "STOP",
        "PARK",
        "ACK",
        "ACK_FAULT",
        "END_SESSION",
        "ENABLE_RELEASED",
        "GUARDS_PASS",
        "DISARM",
        "PHYSICAL_RELEASE",
    }


def test_every_event_has_exactly_one_owner() -> None:
    assert set(EVENT_OWNER) == set(Event)


def test_the_policy_is_not_an_owner() -> None:
    with pytest.raises(ValueError, match="policy"):
        Owner("policy")


def test_supervisor_signals_match_design_3_10() -> None:
    assert {signal.value for signal in Signal} == {
        "DEADLINE_MISS",
        "FRAME_STALE",
        "READ_FAIL",
        "TEMP_HI",
        "VOLT_OUT_OF_BAND",
        "CURRENT_HI",
        "STATUS_BIT",
        "CAGE_HIT",
        "CLAMP_SATURATED",
        "HEARTBEAT_LOST",
    }


def test_by_priority_orders_hardware_then_supervisor_then_operator() -> None:
    pending = [Event.START_AUTO, Event.CLASS_A_FAULT, Event.ESTOP_PRESSED, Event.STOP]
    assert by_priority(pending) == [
        Event.ESTOP_PRESSED,
        Event.CLASS_A_FAULT,
        Event.START_AUTO,
        Event.STOP,
    ]
