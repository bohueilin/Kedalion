"""Stop actions over a MotorBus (appendix Table 8b), one supervisor tick per call.

HOLD re-sends the latched last applied target and never re-samples Present_Position,
which would ratchet the arm down under P-only control. PARK_THEN_RELEASE walks the target
to the rest pose at the PARK cap; torque goes off only after the machine is in a
torque-off state (Table 8c: PARKED, IDLE or E_STOP_ACTIVE). CUT is hardware-only.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from kedalion.safety.limiter import LimitsConfig, clamp_step
from kedalion.safety.states import State
from kedalion.safety.units import RawCodec

if TYPE_CHECKING:
    from kedalion.hardware.bus import MotorBus

TORQUE_OFF_STATES = frozenset({State.PARKED, State.IDLE, State.E_STOP_ACTIVE})


class TorqueOffRefused(RuntimeError):
    """Torque off was asked for outside PARKED, IDLE or E_STOP_ACTIVE."""


class ParkOutcome(StrEnum):
    MOVING = "MOVING"
    AT_REST = "AT_REST"
    TIMED_OUT = "TIMED_OUT"


@dataclass
class ParkRun:
    """State of one PARK move. target starts as the latched HOLD target (LeRobot units)."""

    arm: str
    target: dict[str, float]
    ticks: int = 0
    still_ticks: int = 0
    previous: dict[str, float] | None = None


def hold(bus: "MotorBus", last_applied: dict[str, int]) -> None:
    """One HOLD tick: re-send the latched target. Touches no other register."""
    bus.sync_write("Goal_Position", dict(last_applied))


def hold_expired(ticks_in_hold: int, limits: LimitsConfig) -> bool:
    """True when HOLD has lasted hold.max_s (the supervisor then fires T_HOLD_60s)."""
    return ticks_in_hold >= limits.ticks(limits.hold.max_s)


def park_tick(bus: "MotorBus", codec: RawCodec, run: ParkRun, limits: LimitsConfig) -> ParkOutcome:
    """One PARKING tick. AT_REST: fire Event.AT_REST, then call release().
    TIMED_OUT: fire Event.TIMEOUT_10S and HOLD codec.encode(run.target).
    A bus read failure propagates as ConnectionError before anything is written."""
    park = limits.park
    motors = sorted(run.target)
    rest = park.rest_for(run.arm, motors)
    if run.ticks >= limits.ticks(park.timeout_s):
        return ParkOutcome.TIMED_OUT
    present = codec.decode(bus.sync_read("Present_Position", motors))
    at_rest = all(abs(present[m] - rest[m]) <= park.tolerance(m) for m in motors)
    still = run.previous is not None and all(
        abs(present[m] - run.previous[m]) <= park.still_step(m) for m in motors
    )
    run.still_ticks = run.still_ticks + 1 if at_rest and still else 0
    run.previous = present
    if run.still_ticks >= limits.ticks(park.still_s):
        return ParkOutcome.AT_REST
    run.target, _ = clamp_step(run.target, rest, limits.caps_for(State.PARKING, motors, run.arm))
    bus.sync_write("Goal_Position", codec.encode(run.target))
    run.ticks += 1
    return ParkOutcome.MOVING


def release(bus: "MotorBus", motors: list[str], state: State) -> None:
    """Torque off, only in a Table 8c torque-off state."""
    if state not in TORQUE_OFF_STATES:
        raise TorqueOffRefused(f"torque off is not permitted in {state}")
    bus.sync_write("Torque_Enable", dict.fromkeys(motors, 0))
