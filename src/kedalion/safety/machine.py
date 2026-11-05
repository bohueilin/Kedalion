"""Supervisor state machine: transition table, guards, latching, hash-chained JSONL log.

Source: design section 3.10 (stateDiagram, event ownership, the JSONL rule) and appendix
Tables 8c and 8d. tests/unit/test_safety_transitions.py checks TRANSITIONS edge for edge
against a copy of the diagram. Two documented additions: hardware events self-loop in
E_STOP_ACTIVE ("every state has a hardware-owned transition to E_STOP_ACTIVE"), and
PHYSICAL_RELEASE is a recorded self-loop that the later ACK requires
("PHYSICAL_RELEASE then ACK"). Every fire() call, accepted or refused, appends one
canonical JSON line chained by the Hermes rule (Hermes@5c44823 trace.py:43-93).
END_SESSION re-checks READY guards as required by Tables 2 and 8c, although the
diagram omits brackets on those two edges.
"""

import os
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType

from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex
from kedalion.safety.states import EVENT_OWNER, Event, Owner, State

GENESIS_HASH = "0" * 64  # Hermes@5c44823 src/hermes/evidence/trace.py:43

# Re-checked at every READY entry (Table 8c READY row).
READY_GUARDS = frozenset(
    {
        "registers_match_manifest",  # Table 2 rule; Table 8a S7
        "supply_voltage_in_band",  # Table 8a S14 READY check
        "ports_bound",  # Table 1.27; Table 8a S12
        "calibration_hash_matches",  # Table 8a S12
        "estop_test_passed",  # Table 8a S2 and S12
        "supervising_human_named",  # Table 8a S11
    }
)
# The eight ARMED entry guards of Table 8d.
ARMED_GUARDS = frozenset(
    {
        "promotion_verdict_admissible",  # 8d.1: PROVEN or CONDITIONAL
        "hw_session_authorized",  # 8d.2
        "estop_test_this_session",  # 8d.3
        "enabling_input_held",  # 8d.4
        "watchdog_selftest_passed",  # 8d.5
        "cage_acceptance_matches",  # 8d.6
        "registers_match_manifest",  # 8d.7
        "spec_frozen_if_eval_rollout",  # 8d.8
    }
)
ENABLING_GUARDS = frozenset({"enabling_input_held"})  # START_AUTO [enabling input held]
AT_REST_GUARDS = frozenset({"within_rest_tolerance", "still_for_dwell"})  # Table 8b
FAULT_CLEARED = "fault_condition_cleared"  # Table 8a S8: latched until the cause clears
RELEASE_RECORDED = "physical_release_recorded"  # computed by the machine, never supplied


@dataclass(frozen=True)
class Transition:
    target: State
    guards: frozenset[str] = frozenset()


def _build() -> dict[tuple[State, Event], Transition]:
    table: dict[tuple[State, Event], Transition] = {}

    def add(
        source: State,
        events: tuple[Event, ...],
        target: State,
        guards: frozenset[str] = frozenset(),
    ) -> None:
        for event in events:
            if (source, event) in table:
                raise ValueError(f"duplicate transition: {source} on {event}")
            table[source, event] = Transition(target, guards)

    s, e = State, Event
    add(s.IDLE, (e.ARM,), s.READY, READY_GUARDS)
    add(s.READY, (e.START_TELEOP,), s.TELEOP_RECORD)
    add(s.READY, (e.START_SHADOW,), s.SHADOW)
    add(s.READY, (e.ARM_AUTO,), s.ARMED, ARMED_GUARDS)
    add(s.READY, (e.FAULT,), s.HOLD)
    add(s.ARMED, (e.START_AUTO,), s.AUTONOMOUS_SUPERVISED, ENABLING_GUARDS)
    add(s.ARMED, (e.FAULT,), s.HOLD)
    add(s.AUTONOMOUS_SUPERVISED, (e.CLAMP_COUNTER,), s.SOFT_CLAMP_WARNING)
    add(s.AUTONOMOUS_SUPERVISED, (e.CLASS_A_FAULT, e.STOP, e.ENABLE_RELEASED), s.HOLD)
    add(s.AUTONOMOUS_SUPERVISED, (e.CLASS_B_FAULT, e.PARK), s.PARKING)
    add(s.SOFT_CLAMP_WARNING, (e.COUNTER_CLEAR,), s.AUTONOMOUS_SUPERVISED)
    add(
        s.SOFT_CLAMP_WARNING,
        (e.CLAMP_SATURATED, e.CLASS_A_FAULT, e.STOP, e.ENABLE_RELEASED),
        s.HOLD,
    )
    add(s.SOFT_CLAMP_WARNING, (e.CLASS_B_FAULT, e.PARK), s.PARKING)
    add(s.TELEOP_RECORD, (e.CLASS_A_FAULT, e.STOP), s.HOLD)
    add(s.TELEOP_RECORD, (e.END_SESSION,), s.READY, READY_GUARDS)
    add(s.TELEOP_RECORD, (e.CLASS_B_FAULT,), s.PARKING)
    add(s.SHADOW, (e.CLASS_A_FAULT, e.CLASS_B_FAULT, e.STOP), s.HOLD)
    add(s.SHADOW, (e.END_SESSION,), s.READY, READY_GUARDS)
    add(s.HOLD, (e.ACK,), s.READY, READY_GUARDS)
    add(s.HOLD, (e.PARK, e.T_HOLD_60S), s.PARKING)
    add(s.HOLD, (e.LATCH_FAULT,), s.FAULT_LATCHED)
    add(s.FAULT_LATCHED, (e.ACK_FAULT,), s.RECOVERY)
    add(s.FAULT_LATCHED, (e.ACK,), s.READY, READY_GUARDS | {FAULT_CLEARED})
    add(s.RECOVERY, (e.GUARDS_PASS,), s.READY, READY_GUARDS)
    add(s.RECOVERY, (e.PARK,), s.PARKING)
    add(s.PARKING, (e.AT_REST,), s.PARKED, AT_REST_GUARDS)
    add(s.PARKING, (e.TIMEOUT_10S,), s.HOLD)
    add(s.PARKED, (e.DISARM,), s.IDLE)
    add(s.PARKED, (e.ARM,), s.READY, READY_GUARDS)
    hardware = (e.ESTOP_PRESSED, e.POWER_LOST, e.USB_GONE)
    for state in State:
        # IDLE takes only ESTOP_PRESSED: power and USB loss show up through bus reads,
        # which may not run in IDLE (design 3.10).
        add(state, (e.ESTOP_PRESSED,) if state is s.IDLE else hardware, s.E_STOP_ACTIVE)
    add(s.E_STOP_ACTIVE, (e.PHYSICAL_RELEASE,), s.E_STOP_ACTIVE)
    add(s.E_STOP_ACTIVE, (e.ACK,), s.IDLE, frozenset({RELEASE_RECORDED}))
    return table


TRANSITIONS: Mapping[tuple[State, Event], Transition] = MappingProxyType(_build())


@dataclass(frozen=True)
class TransitionRecord:
    sequence: int
    source: State
    target: State
    event: Event
    owner: Owner
    accepted: bool
    guard_results: Mapping[str, bool]
    reason_code: str
    reaction_class: str | None
    t_mono_ns: int
    t_wall: str
    previous_hash: str
    current_hash: str


class IllegalTransition(Exception):
    """No edge for (state, event), or the wrong owner fired it. The refusal is logged."""

    def __init__(self, message: str, record: TransitionRecord) -> None:
        super().__init__(message)
        self.record = record


class GuardFailed(IllegalTransition):
    """The edge exists but at least one guard is False or missing (missing counts as False)."""


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


class SupervisorMachine:
    """The only writer of supervisor state. Demotion and promotion both go through fire()."""

    def __init__(
        self,
        state: State = State.IDLE,
        log_path: Path | None = None,
        *,
        mono_ns: Callable[[], int] = time.monotonic_ns,
        wall: Callable[[], str] = _utc_now,
    ) -> None:
        self.state = State(state)
        self._log_path = Path(log_path) if log_path is not None else None
        log = self._log_path
        if log is not None and log.exists() and log.stat().st_size > 0:
            raise FileExistsError(f"transition log already has records: {log.name}")
        self._mono_ns = mono_ns
        self._wall = wall
        self._sequence = 0
        self._previous_hash = GENESIS_HASH
        self._release_recorded = False
        self.records: list[TransitionRecord] = []

    def can_fire(self, event: Event) -> bool:
        return (self.state, Event(event)) in TRANSITIONS

    def fire(
        self,
        event: Event,
        owner: Owner,
        guards: Mapping[str, bool] | None = None,
        *,
        reason_code: str = "",
        reaction_class: str | None = None,
    ) -> TransitionRecord:
        event, owner = Event(event), Owner(owner)
        supplied = dict(guards or {})
        if RELEASE_RECORDED in supplied:
            raise ValueError(f"guard {RELEASE_RECORDED!r} is computed by the machine")
        source = self.state
        context = {
            "from": source.value,
            "event": event.value,
            "owner": owner.value,
            "reason_code": reason_code,
            "reaction_class": reaction_class,
        }
        edge = TRANSITIONS.get((source, event))
        if edge is None or EVENT_OWNER[event] != owner:
            problem = (
                f"no transition from {source} on {event}"
                if edge is None
                else f"{event} is owned by {EVENT_OWNER[event]}, not {owner}"
            )
            raise IllegalTransition(problem, self._append(context, source, False, {}))
        results = {name: supplied.get(name) is True for name in sorted(edge.guards)}
        if RELEASE_RECORDED in edge.guards:
            results[RELEASE_RECORDED] = self._release_recorded
        failed = sorted(name for name, ok in results.items() if not ok)
        if failed:
            refused = self._append(context, source, False, results)
            raise GuardFailed(f"{source} on {event}: guards failed: {', '.join(failed)}", refused)
        record = self._append(context, edge.target, True, results)
        self.state = edge.target
        if edge.target is State.E_STOP_ACTIVE:
            self._release_recorded = event is Event.PHYSICAL_RELEASE
        return record

    def _append(
        self,
        context: dict[str, str | None],
        target: State,
        accepted: bool,
        guard_results: dict[str, bool],
    ) -> TransitionRecord:
        t_mono_ns, t_wall = self._mono_ns(), self._wall()
        body = {
            "sequence": self._sequence,
            "t_mono_ns": t_mono_ns,
            "t_wall": t_wall,
            **context,
            "to": target.value,
            "accepted": accepted,
            "guard_results": guard_results,
            "previous_hash": self._previous_hash,
        }
        current = sha256_hex(canonical_json_bytes(body))
        if self._log_path is not None:
            with self._log_path.open("ab") as handle:
                handle.write(canonical_json_bytes({**body, "current_hash": current}) + b"\n")
                handle.flush()
                os.fsync(handle.fileno())
        record = TransitionRecord(
            sequence=self._sequence,
            source=State(context["from"]),
            target=target,
            event=Event(context["event"]),
            owner=Owner(context["owner"]),
            accepted=accepted,
            guard_results=MappingProxyType(dict(guard_results)),
            reason_code=str(context["reason_code"]),
            reaction_class=context["reaction_class"],
            t_mono_ns=t_mono_ns,
            t_wall=t_wall,
            previous_hash=self._previous_hash,
            current_hash=current,
        )
        self._sequence += 1
        self._previous_hash = current
        self.records.append(record)
        return record
