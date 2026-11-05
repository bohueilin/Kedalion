"""States, events and owners of the supervisor state machine.

Source: design section 3.10 (stateDiagram and the event-ownership paragraph) and
appendix Table 8c. The policy owns no transition, so Owner has no policy member.
"""

from collections.abc import Iterable, Mapping
from enum import StrEnum
from types import MappingProxyType


class State(StrEnum):
    """The 13 states of design 3.10."""

    IDLE = "IDLE"
    READY = "READY"
    TELEOP_RECORD = "TELEOP_RECORD"
    SHADOW = "SHADOW"
    ARMED = "ARMED"
    AUTONOMOUS_SUPERVISED = "AUTONOMOUS_SUPERVISED"
    SOFT_CLAMP_WARNING = "SOFT_CLAMP_WARNING"
    HOLD = "HOLD"
    FAULT_LATCHED = "FAULT_LATCHED"
    RECOVERY = "RECOVERY"
    PARKING = "PARKING"
    PARKED = "PARKED"
    E_STOP_ACTIVE = "E_STOP_ACTIVE"


class Owner(StrEnum):
    """Who may fire an event. Rank: hardware > supervisor > operator."""

    HARDWARE = "hardware"
    SUPERVISOR = "supervisor"
    OPERATOR = "operator"


class Event(StrEnum):
    """Transition events, spelled as in the design 3.10 diagram.

    LATCH_FAULT is the diagram's "fault latched (reason_code, class)" edge.
    CLASS_A_FAULT, CLASS_B_FAULT and FAULT name reaction classes of supervisor signals.
    """

    ESTOP_PRESSED = "ESTOP_PRESSED"
    POWER_LOST = "POWER_LOST"
    USB_GONE = "USB_GONE"
    CLASS_A_FAULT = "CLASS_A_FAULT"
    CLASS_B_FAULT = "CLASS_B_FAULT"
    FAULT = "FAULT"
    CLAMP_SATURATED = "CLAMP_SATURATED"
    LATCH_FAULT = "LATCH_FAULT"
    T_HOLD_60S = "T_HOLD_60s"
    TIMEOUT_10S = "TIMEOUT_10s"
    AT_REST = "AT_REST"
    CLAMP_COUNTER = "CLAMP_COUNTER"
    COUNTER_CLEAR = "COUNTER_CLEAR"
    ARM = "ARM"
    ARM_AUTO = "ARM_AUTO"
    START_TELEOP = "START_TELEOP"
    START_SHADOW = "START_SHADOW"
    START_AUTO = "START_AUTO"
    STOP = "STOP"
    PARK = "PARK"
    ACK = "ACK"
    ACK_FAULT = "ACK_FAULT"
    END_SESSION = "END_SESSION"
    ENABLE_RELEASED = "ENABLE_RELEASED"
    GUARDS_PASS = "GUARDS_PASS"
    DISARM = "DISARM"
    PHYSICAL_RELEASE = "PHYSICAL_RELEASE"


class Signal(StrEnum):
    """Supervisor signals of design 3.10. They become reason codes, not transition events."""

    DEADLINE_MISS = "DEADLINE_MISS"
    FRAME_STALE = "FRAME_STALE"
    READ_FAIL = "READ_FAIL"
    TEMP_HI = "TEMP_HI"
    VOLT_OUT_OF_BAND = "VOLT_OUT_OF_BAND"
    CURRENT_HI = "CURRENT_HI"
    STATUS_BIT = "STATUS_BIT"
    CAGE_HIT = "CAGE_HIT"
    CLAMP_SATURATED = "CLAMP_SATURATED"
    HEARTBEAT_LOST = "HEARTBEAT_LOST"


_HARDWARE_EVENTS = (Event.ESTOP_PRESSED, Event.POWER_LOST, Event.USB_GONE)
_SUPERVISOR_EVENTS = (
    Event.CLASS_A_FAULT,
    Event.CLASS_B_FAULT,
    Event.FAULT,
    Event.CLAMP_SATURATED,
    Event.LATCH_FAULT,
    Event.T_HOLD_60S,
    Event.TIMEOUT_10S,
    Event.AT_REST,
    Event.CLAMP_COUNTER,
    Event.COUNTER_CLEAR,
)


def _owners() -> dict[Event, Owner]:
    owners = dict.fromkeys(Event, Owner.OPERATOR)
    owners.update(dict.fromkeys(_SUPERVISOR_EVENTS, Owner.SUPERVISOR))
    owners.update(dict.fromkeys(_HARDWARE_EVENTS, Owner.HARDWARE))
    return owners


EVENT_OWNER: Mapping[Event, Owner] = MappingProxyType(_owners())
OWNER_RANK: Mapping[Owner, int] = MappingProxyType(
    {Owner.HARDWARE: 0, Owner.SUPERVISOR: 1, Owner.OPERATOR: 2}
)


def by_priority(events: Iterable[Event]) -> list[Event]:
    """Order pending events hardware > supervisor > operator; stable within one owner."""
    return sorted(events, key=lambda event: OWNER_RANK[EVENT_OWNER[event]])
