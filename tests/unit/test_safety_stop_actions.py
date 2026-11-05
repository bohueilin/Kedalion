from pathlib import Path

import pytest

from kedalion.hardware.bus import FakeBus
from kedalion.safety.config import NotMeasuredError, load_yaml
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.machine import SupervisorMachine
from kedalion.safety.states import Event, Owner, State
from kedalion.safety.stop_actions import (
    ParkOutcome,
    ParkRun,
    TorqueOffRefused,
    hold,
    hold_expired,
    park_tick,
    release,
)
from kedalion.safety.units import JointCalibration, RawCodec

REPO = Path(__file__).resolve().parents[2]
LIMITS_PATH = REPO / "configs" / "safety" / "limits.yaml"
ARM = [
    "shoulder_pan",
    "shoulder_lift",
    "elbow_flex",
    "wrist_flex",
    "wrist_roll",
    "gripper",
]
CODEC = RawCodec(
    {m: JointCalibration(0, 4095, degrees=True) for m in ARM[:5]}
    | {"gripper": JointCalibration(1000, 3000, degrees=False)}
)
START = {
    "shoulder_pan": 20.0,
    "shoulder_lift": 30.0,
    "elbow_flex": -40.0,
    "wrist_flex": 10.0,
    "wrist_roll": 0.0,
    "gripper": 50.0,
}
# Test-only rest pose and stillness values; the shipped file keeps them TBD-measure.
REST = {
    "shoulder_pan": 0.0,
    "shoulder_lift": -15.0,
    "elbow_flex": 70.0,
    "wrist_flex": 0.0,
    "wrist_roll": 0.0,
    "gripper": 10.0,
}


def measured_limits() -> LimitsConfig:
    data = load_yaml(LIMITS_PATH)
    data["clamp_monitor"]["warning_clamped_ticks_in_window"] = 3
    data["park"]["rest_pose"] = {"follower_left": REST}
    data["park"]["rest_tolerance_gripper"] = 2.0
    data["park"]["still_max_step_arm_deg"] = 0.1
    data["park"]["still_max_step_gripper"] = 0.1
    return LimitsConfig.model_validate(data)


LIMITS = measured_limits()


def bus_at(pose: dict[str, float], *, track_goal: bool) -> FakeBus:
    return FakeBus(
        {
            "Present_Position": CODEC.encode(pose),
            "Torque_Enable": dict.fromkeys(ARM, 1),
        },
        track_goal=track_goal,
    )


def test_hold_resends_the_latched_target_and_never_reads() -> None:
    latched = CODEC.encode(START)
    bus = bus_at(START, track_goal=False)
    for sag in (0, 5, 10):
        bus.registers["Present_Position"]["shoulder_lift"] = latched["shoulder_lift"] - sag
        hold(bus, latched)
    assert bus.calls == [("write", "Goal_Position", latched)] * 3


def test_hold_expires_after_sixty_seconds_of_ticks() -> None:
    assert not hold_expired(60 * 30 - 1, LIMITS)
    assert hold_expired(60 * 30, LIMITS)


def test_park_walks_to_rest_at_the_park_cap_then_reports_at_rest() -> None:
    bus = bus_at(START, track_goal=True)
    run = ParkRun(arm="follower_left", target=dict(START))
    outcomes = []
    while (outcome := park_tick(bus, CODEC, run, LIMITS)) is ParkOutcome.MOVING:
        outcomes.append(outcome)
    assert outcome is ParkOutcome.AT_REST
    goals = [CODEC.decode(g) for g in bus.writes("Goal_Position")]
    for before, after in zip([START, *goals], goals, strict=False):
        for m in ARM:
            cap = 5.0 if m == "gripper" else 1.0
            assert abs(after[m] - before[m]) <= cap + 0.1, m
    final = CODEC.decode(bus.registers["Present_Position"])
    assert all(abs(final[m] - REST[m]) <= 0.1 for m in ARM)
    assert len(outcomes) == 110 + 15  # elbow 110 deg at 1 deg/tick, then 0.5 s still
    assert bus.writes("Torque_Enable") == []


def test_release_only_after_the_machine_reaches_parked() -> None:
    bus = bus_at(REST, track_goal=True)
    machine = SupervisorMachine(State.PARKING)
    with pytest.raises(TorqueOffRefused, match="PARKING"):
        release(bus, ARM, machine.state)
    machine.fire(
        Event.AT_REST,
        Owner.SUPERVISOR,
        {"within_rest_tolerance": True, "still_for_dwell": True},
    )
    release(bus, ARM, machine.state)
    assert bus.calls[-1] == ("write", "Torque_Enable", dict.fromkeys(ARM, 0))


def test_a_stuck_arm_times_out_without_torque_off_and_holds_the_last_target() -> None:
    bus = bus_at(START, track_goal=False)
    run = ParkRun(arm="follower_left", target=dict(START))
    outcomes = [park_tick(bus, CODEC, run, LIMITS) for _ in range(301)]
    assert outcomes[:300] == [ParkOutcome.MOVING] * 300
    assert outcomes[300] is ParkOutcome.TIMED_OUT
    assert bus.writes("Torque_Enable") == []
    machine = SupervisorMachine(State.PARKING)
    machine.fire(Event.TIMEOUT_10S, Owner.SUPERVISOR, {})
    hold(bus, CODEC.encode(run.target))
    assert machine.state is State.HOLD
    assert bus.calls[-1] == ("write", "Goal_Position", CODEC.encode(run.target))


def test_a_read_failure_during_park_writes_nothing() -> None:
    bus = bus_at(START, track_goal=True)
    bus.absent.add("elbow_flex")
    run = ParkRun(arm="follower_left", target=dict(START))
    with pytest.raises(ConnectionError):
        park_tick(bus, CODEC, run, LIMITS)
    assert bus.writes("Goal_Position") == []


def test_shipped_limits_refuse_to_park_before_any_bus_io() -> None:
    bus = bus_at(START, track_goal=True)
    run = ParkRun(arm="follower_left", target=dict(START))
    with pytest.raises(NotMeasuredError, match="rest_pose"):
        park_tick(bus, CODEC, run, LimitsConfig.from_yaml(LIMITS_PATH))
    assert bus.calls == []
