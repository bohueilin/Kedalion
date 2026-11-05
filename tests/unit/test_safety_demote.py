"""Hardware-free rehearsals of Table 8e rows 5 and 6 (camera freeze, servo loss)."""

from pathlib import Path

from kedalion.safety.demote import demote
from kedalion.safety.liveness import (
    LivenessConfig,
    LivenessMonitor,
    LivenessTick,
    Reaction,
)
from kedalion.safety.machine import SupervisorMachine
from kedalion.safety.states import Event, State

REPO = Path(__file__).resolve().parents[2]
CFG = LivenessConfig.from_yaml(REPO / "configs" / "safety" / "liveness.yaml")


def drive(machine: SupervisorMachine, ticks: list[LivenessTick]) -> list[State]:
    monitor = LivenessMonitor(CFG)
    states = []
    for tick in ticks:
        demote(machine, monitor.observe(tick), monitor.reasons)
        states.append(machine.state)
    return states


def test_frozen_camera_holds_before_the_500_ms_timeout_then_latches() -> None:
    machine = SupervisorMachine(State.AUTONOMOUS_SUPERVISED)
    frozen = [LivenessTick(camera_age_s={"wrist_left": k / CFG.loop_hz}) for k in range(40)]
    states = drive(machine, frozen)
    first_hold = states.index(State.HOLD)
    assert first_hold == 5  # age 5/30 s = 167 ms > 150 ms; Table 8e: 150 ms + 1 tick
    assert first_hold / CFG.loop_hz < 0.5
    assert states.index(State.FAULT_LATCHED) == 31  # age 31/30 s > 1 s
    latch = machine.records[-1]
    assert (latch.event, latch.reason_code, latch.reaction_class) == (
        Event.LATCH_FAULT,
        "FRAME_STALE:wrist_left",
        "A",
    )


def test_servo_loss_holds_in_two_ticks_and_latches_in_five() -> None:
    machine = SupervisorMachine(State.TELEOP_RECORD)
    lost = [LivenessTick(motors_absent=frozenset({"elbow_flex"}))] * 5
    assert drive(machine, lost) == [
        State.TELEOP_RECORD,
        State.HOLD,
        State.HOLD,
        State.HOLD,
        State.FAULT_LATCHED,
    ]
    assert [r.event for r in machine.records] == [
        Event.CLASS_A_FAULT,
        Event.LATCH_FAULT,
    ]


def test_ready_uses_the_fault_edge() -> None:
    machine = SupervisorMachine(State.READY)
    demote(machine, Reaction.HOLD, ["READ_FAIL:gripper"])
    assert machine.state is State.HOLD
    assert machine.records[-1].event is Event.FAULT


def test_fault_from_an_active_state_passes_through_hold() -> None:
    machine = SupervisorMachine(State.SHADOW)
    demote(machine, Reaction.FAULT, ["FRAME_STALE:top"])
    assert [(r.source, r.target) for r in machine.records] == [
        (State.SHADOW, State.HOLD),
        (State.HOLD, State.FAULT_LATCHED),
    ]


def test_skip_inference_and_none_change_nothing() -> None:
    machine = SupervisorMachine(State.AUTONOMOUS_SUPERVISED)
    assert demote(machine, Reaction.SKIP_INFERENCE, ["FRAME_STALE:top"]) == []
    assert demote(machine, Reaction.NONE, []) == []
    assert machine.state is State.AUTONOMOUS_SUPERVISED


def test_parking_and_idle_are_left_alone() -> None:
    for state in (State.PARKING, State.IDLE, State.PARKED, State.E_STOP_ACTIVE):
        machine = SupervisorMachine(state)
        assert demote(machine, Reaction.FAULT, ["READ_FAIL:m"]) == []
        assert machine.state is state
