"""Apply a liveness reaction to the state machine. Demote only (design 3.5: "demote only").

HOLD enters HOLD through the edge the current state has (FAULT from READY or ARMED,
CLASS_A_FAULT from the active states). FAULT goes to FAULT_LATCHED via HOLD (Table 5).
States without such an edge are left alone; for example PARKING keeps parking until
AT_REST or TIMEOUT_10s, exactly as the design 3.10 diagram allows.
"""

from collections.abc import Sequence

from kedalion.safety.liveness import Reaction
from kedalion.safety.machine import SupervisorMachine, TransitionRecord
from kedalion.safety.states import Event, Owner


def demote(
    machine: SupervisorMachine, reaction: Reaction, reasons: Sequence[str]
) -> list[TransitionRecord]:
    reason = ";".join(reasons)
    records: list[TransitionRecord] = []
    if reaction in (Reaction.HOLD, Reaction.FAULT):
        for event in (Event.FAULT, Event.CLASS_A_FAULT):
            if machine.can_fire(event):
                records.append(
                    machine.fire(event, Owner.SUPERVISOR, reason_code=reason, reaction_class="A")
                )
                break
    if reaction is Reaction.FAULT and machine.can_fire(Event.LATCH_FAULT):
        records.append(
            machine.fire(
                Event.LATCH_FAULT,
                Owner.SUPERVISOR,
                reason_code=reason,
                reaction_class="A",
            )
        )
    return records
