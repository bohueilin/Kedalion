import json
from pathlib import Path

import pytest

from kedalion.bringup.limits import caps_for_mode
from kedalion.bringup.supervision import (
    Level,
    Supervisor,
    SupervisorConfig,
    fault_cleared,
    open_session,
    ready_voltage,
    resume_session,
    telemetry_level,
)
from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig, LivenessMonitor
from kedalion.safety.machine import ARMED_GUARDS, FAULT_CLEARED, READY_GUARDS, SupervisorMachine
from kedalion.safety.states import State

REPO = Path(__file__).resolve().parents[3]
CFG = SupervisorConfig.from_yaml(REPO / "configs/safety/supervisor.yaml")
LIMITS = LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml")
LIVENESS = LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml")
KEYS = ["left_shoulder_pan.pos", "left_gripper.pos"]
GUARDS = dict.fromkeys(READY_GUARDS | ARMED_GUARDS | {FAULT_CLEARED}, True)
SLOT = 1_000_000_000 // LIVENESS.loop_hz


class Clock:
    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now


def temps(celsius):
    return {"Present_Temperature": {"left/shoulder_pan": celsius, "left/gripper": 30}}


def test_shipped_config_holds_the_s8_temperatures():
    t = CFG.temperature_c
    # Table 8a S8: 50 C warn, 55 C no new episode, 60 C PARK, 65 C FAULT
    assert (t.warn, t.no_new_episode, t.park, t.fault) == (50.0, 55.0, 60.0, 65.0)
    assert t.fault_clear == 50.0  # Table 8a S8: clears at <= 50 C


def test_telemetry_levels_follow_s8_and_s14():
    levels = [telemetry_level(temps(c), None, CFG)[0] for c in (49, 50, 55, 60, 65)]
    assert levels == ["NONE", "WARN", "NO_NEW_EPISODE", "PARK", "FAULT"]
    volts = [
        telemetry_level({"Present_Voltage": {"left/gripper": v}}, None, CFG)[0]
        for v in (120, 109, 104, 131)
    ]
    assert volts == ["NONE", "HOLD", "PARK", "PARK"]
    status = [telemetry_level(None, {"left/gripper": s}, CFG)[0] for s in (0, 1, 8, 32, 2)]
    assert status == ["NONE", "FAULT", "FAULT", "PARK", "HOLD"]
    level, reasons = telemetry_level({"Present_Voltage": "ConnectionError: x"}, None, CFG)
    assert (level, reasons) == (Level.HOLD, ["READ_FAIL:Present_Voltage"])
    assert ready_voltage({"Present_Voltage": {"left/gripper": 121}}, CFG)
    assert not ready_voltage({"Present_Voltage": {"left/gripper": 112}}, CFG)
    assert fault_cleared(temps(50), CFG) and not fault_cleared(temps(51), CFG)
    test = CFG.thermal_test(22.0).temperature_c
    assert (test.warn, test.no_new_episode, test.park, test.fault) == (27.0, 27.0, 27.0, 65.0)


def test_supervisor_applies_levels_and_the_deadline_through_the_machine(tmp_path):
    def fresh(name):
        machine = SupervisorMachine(log_path=tmp_path / f"{name}.jsonl")
        open_session(machine, State.TELEOP_RECORD, GUARDS)
        return Supervisor(machine, CFG, LIMITS, LIVENESS)

    park = fresh("park")
    park.observe({"telemetry": temps(61)}, tick=1)
    assert park.state is State.PARKING
    assert "TEMP_HI" in park.reactions[-1]["reason"]
    hold = fresh("hold")
    hold.deadline(0, 3 * SLOT, 3, fresh=True)  # Table 8e row 4: 2 missed ticks keep running
    assert hold.state is State.TELEOP_RECORD
    hold.deadline(0, 4 * SLOT, 4, fresh=True)  # 3 missed ticks
    assert hold.state is State.HOLD
    assert fresh("refusal").episode_start_refusal(temps(55)).startswith("TEMP_HI")


def session(tmp_path, fake_bimanual, limits=LIMITS, release=None, on_mode=None, **extra):
    machine = SupervisorMachine(log_path=tmp_path / "transitions.jsonl")
    open_session(machine, State.TELEOP_RECORD, GUARDS)
    supervisor = Supervisor(machine, CFG, limits, LIVENESS)
    clock = Clock()
    robot = GuardedRobot(
        fake_bimanual,
        caps_for_mode(REPO / "configs/safety/limits.yaml", "TELEOP", KEYS),
        supervisor=supervisor,
        release=release,
        on_mode=on_mode,
        clock=clock,
        **extra,
    )
    robot.get_observation()
    return robot, machine, clock


def events(tmp_path):
    lines = (tmp_path / "transitions.jsonl").read_text().splitlines()
    return [(json.loads(x)["event"], json.loads(x)["to"]) for x in lines]


def test_thermal_park_runs_g5_park_to_parked_then_releases(tmp_path, fake_bimanual):
    rest = {"follower_left": {"shoulder_pan": 0.0, "gripper": 10.0}}
    park = LIMITS.park.model_copy(
        update={
            "rest_pose": rest,
            "rest_tolerance_gripper": 1.0,
            "still_max_step_arm_deg": 0.1,
            "still_max_step_gripper": 0.1,
        }
    )
    released, modes = [], []
    robot, machine, _ = session(
        tmp_path,
        fake_bimanual,
        limits=LIMITS.model_copy(update={"park": park}),
        release=released.append,
        on_mode=modes.append,
    )
    action = {"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0}
    robot.send_action(action)
    fake_bimanual.last_tick = {"telemetry": temps(61), "status_byte": None}
    robot.get_observation()
    assert machine.state is State.PARKING
    for _ in range(LIMITS.ticks(LIMITS.park.still_s) + 2):
        robot.get_observation()
        robot.send_action({"left_shoulder_pan.pos": 30.0, "left_gripper.pos": 10.0})
    assert machine.state is State.PARKED
    assert released == [State.PARKED]
    assert modes == ["PARK"]  # D-09: PARK session registers written on the mode change
    assert {s["left_shoulder_pan.pos"] for s in fake_bimanual.sent} == {0.0}
    sent = len(fake_bimanual.sent)
    robot.send_action(action)
    assert len(fake_bimanual.sent) == sent  # no Goal_Position write after torque off
    assert ("CLASS_B_FAULT", "PARKING") in events(tmp_path)
    assert ("AT_REST", "PARKED") in events(tmp_path)


def test_park_without_a_measured_rest_pose_times_out_to_hold(tmp_path, fake_bimanual):
    robot, machine, _ = session(tmp_path, fake_bimanual)
    fake_bimanual.last_tick = {"telemetry": {"Present_Voltage": {"left/gripper": 104}}}
    robot.get_observation()
    for _ in range(LIMITS.ticks(LIMITS.park.timeout_s)):
        robot.send_action({"left_shoulder_pan.pos": 3.0, "left_gripper.pos": 10.0})
    assert machine.state is State.HOLD
    assert {s["left_shoulder_pan.pos"] for s in fake_bimanual.sent} == {0.0}
    assert robot.hold_reason == "VOLT_OUT_OF_BAND"


def test_status_fault_latches_via_hold_and_needs_the_fault_cleared(tmp_path, fake_bimanual):
    robot, machine, _ = session(tmp_path, fake_bimanual)
    fake_bimanual.last_tick = {"status_byte": {"left/gripper": 8}}
    robot.get_observation()
    assert machine.state is State.FAULT_LATCHED
    assert events(tmp_path)[-2:] == [("CLASS_A_FAULT", "HOLD"), ("LATCH_FAULT", "FAULT_LATCHED")]
    robot.send_action({"left_shoulder_pan.pos": 3.0, "left_gripper.pos": 10.0})
    assert fake_bimanual.sent[-1]["left_shoulder_pan.pos"] == 0.0
    with pytest.raises(RuntimeError):
        robot.resume()
    resume_session(machine, State.TELEOP_RECORD, GUARDS)
    robot.resume()
    robot.send_action({"left_shoulder_pan.pos": 3.0, "left_gripper.pos": 10.0})
    assert fake_bimanual.sent[-1]["left_shoulder_pan.pos"] == 3.0


def test_deadline_watchdog_holds_after_more_than_two_missed_ticks(tmp_path, fake_bimanual):
    robot, machine, clock = session(tmp_path, fake_bimanual)
    action = {"left_shoulder_pan.pos": 1.0, "left_gripper.pos": 10.0}
    robot.send_action(action)
    for stall in (1, 2):  # Table 8e row 4: 1 and 2 missed ticks keep running
        clock.now += (stall + 1) * SLOT
        robot.send_action(action)
        assert machine.state is State.TELEOP_RECORD
    clock.now += 4 * SLOT  # 3 missed ticks
    robot.send_action({"left_shoulder_pan.pos": 4.0, "left_gripper.pos": 10.0})
    assert machine.state is State.HOLD
    assert robot.hold_reason == "DEADLINE_MISS"
    assert fake_bimanual.sent[-1]["left_shoulder_pan.pos"] == 1.0  # the late action is dropped


def test_policy_grace_then_fault_latched_never_torque_off(tmp_path, fake_bimanual):
    released = []
    robot, machine, clock = session(tmp_path, fake_bimanual, release=released.append)
    robot.send_action({"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0})
    states = []
    for _ in range(round(CFG.policy_grace_s * LIVENESS.loop_hz) + 1):
        clock.now += SLOT
        robot.get_observation()
        robot.hold_tick()
        states.append(machine.state)
    hold_at = states.index(State.HOLD)
    assert hold_at == LIVENESS.policy_deadline_miss_ticks  # the third tick without an action
    assert states[-1] is State.FAULT_LATCHED
    assert released == []
    assert {s["left_shoulder_pan.pos"] for s in fake_bimanual.sent} == {0.0}


def test_no_new_episode_at_55_c(tmp_path, fake_bimanual):
    robot, _, _ = session(tmp_path, fake_bimanual)
    assert "no Present_Temperature" in robot.episode_start_refusal()
    fake_bimanual.last_tick = {"telemetry": temps(54)}
    robot.get_observation()
    assert robot.episode_start_refusal() is None
    fake_bimanual.last_tick = {"telemetry": temps(55)}
    robot.get_observation()
    assert robot.episode_start_refusal().startswith("TEMP_HI:left/shoulder_pan=55")


def test_a_failed_mode_write_falls_back_to_hold(tmp_path, fake_bimanual):
    def broken(mode):
        raise RuntimeError(f"{mode}: Acceleration read-back 254")

    robot, machine, _ = session(tmp_path, fake_bimanual, on_mode=broken)
    fake_bimanual.last_tick = {"telemetry": temps(60)}
    robot.get_observation()
    robot.send_action({"left_shoulder_pan.pos": 3.0, "left_gripper.pos": 10.0})
    assert machine.state is State.HOLD
    assert events(tmp_path)[-1] == ("TIMEOUT_10s", "HOLD")
    assert fake_bimanual.sent[-1]["left_shoulder_pan.pos"] == 0.0


def test_estop_contact_latches_estop_active_and_nothing_more_is_sent(tmp_path, fake_bimanual):
    contact, released = {"open": False}, []
    robot, machine, _ = session(
        tmp_path, fake_bimanual, release=released.append, estop_open=lambda: contact["open"]
    )
    action = {"left_shoulder_pan.pos": 1.0, "left_gripper.pos": 10.0}
    robot.send_action(action)
    contact["open"] = True  # Table 8a S1: the monitoring contact opens when the e-stop is pressed
    robot.send_action(action)
    robot.hold_tick()
    assert machine.state is State.E_STOP_ACTIVE
    assert events(tmp_path)[-1] == ("ESTOP_PRESSED", "E_STOP_ACTIVE")
    assert len(fake_bimanual.sent) == 1  # no Goal_Position write once the contact is open
    assert released == [State.E_STOP_ACTIVE]
    assert robot.hold_reason == "ESTOP_PRESSED"


def test_no_goal_write_after_a_failed_bus_read(tmp_path, fake_bimanual):
    robot, machine, _ = session(tmp_path, fake_bimanual)
    action = {"left_shoulder_pan.pos": 1.0, "left_gripper.pos": 10.0}
    robot.send_action(action)
    fake_bimanual.obs_error = ConnectionError("no status packet")  # Table 8e row 6
    robot.get_observation()
    for _ in range(LIMITS.ticks(LIMITS.hold.max_s) + 1):
        robot.send_action(action)
    assert machine.state is State.HOLD  # no PARK move: it would write goals
    assert len(fake_bimanual.sent) == 1
    assert robot.holding
    resume_session(machine, State.TELEOP_RECORD, GUARDS)
    with pytest.raises(RuntimeError):
        robot.resume()


def test_failed_reads_reach_fault_latched_through_liveness(tmp_path, fake_bimanual):
    robot, machine, _ = session(
        tmp_path, fake_bimanual, liveness=LivenessMonitor(LIVENESS), slot_ns=SLOT
    )
    fake_bimanual.obs_error = ConnectionError("no status packet")
    fake_bimanual.last_tick = {"read_error": "ConnectionError: no status packet"}  # SidecarRobot
    for _ in range(LIVENESS.motor_absent_fault_ticks):  # Table 5: absent 5 ticks -> FAULT
        robot.get_observation()
    assert machine.state is State.FAULT_LATCHED
    assert events(tmp_path)[-2:] == [("CLASS_A_FAULT", "HOLD"), ("LATCH_FAULT", "FAULT_LATCHED")]


def test_a_failed_park_write_is_retried_on_the_next_parking_entry(tmp_path, fake_bimanual):
    calls = []

    def flaky(mode):
        calls.append(mode)
        if len(calls) == 1:
            raise RuntimeError(f"{mode}: Torque_Limit read-back differs")

    robot, machine, _ = session(tmp_path, fake_bimanual, on_mode=flaky)
    fake_bimanual.last_tick = {"telemetry": temps(60)}
    robot.get_observation()
    action = {"left_shoulder_pan.pos": 3.0, "left_gripper.pos": 10.0}
    robot.send_action(action)
    assert machine.state is State.HOLD
    for _ in range(LIMITS.ticks(LIMITS.hold.max_s) + 1):  # Table 8b: HOLD <= 60 s, then PARK
        robot.send_action(action)
    assert machine.state is State.PARKING
    assert calls == ["PARK", "PARK"]  # D-09: the PARK registers are written on the new entry


def test_thermal_test_threshold_stays_below_the_normal_park():
    assert CFG.thermal_test(22.0).temperature_c.park == 27.0
    with pytest.raises(ValueError):
        CFG.thermal_test(56.0)  # Table 8e row 9: never heat a servo past the normal PARK


@pytest.mark.parametrize("register", ["Status", "Present_Temperature", "Present_Voltage"])
def test_failed_register_poll_suppresses_goals_in_the_same_tick(
    tmp_path, fake_bimanual, monkeypatch, register
):
    fake_bimanual.cameras["wrist_left"].latest_timestamp = 0.0
    sidecar = SidecarRobot(
        fake_bimanual, 1, 1, ["Present_Temperature", "Present_Voltage"], clock=Clock()
    )
    path = tmp_path / "sidecar.jsonl"
    sidecar.open_sidecar(path, "record", 0)
    robot, machine, _ = session(tmp_path, sidecar, liveness=LivenessMonitor(LIVENESS), slot_ns=SLOT)
    action = {"left_shoulder_pan.pos": 1.0, "left_gripper.pos": 10.0}
    robot.send_action(action)
    bus = fake_bimanual.left_arm.bus
    original = bus.sync_read

    def failing(name, *args, **kwargs):
        if name == register:
            raise ConnectionError("register read failed")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(bus, "sync_read", failing)
    for _ in range(LIVENESS.motor_absent_fault_ticks):
        robot.get_observation()  # positions are still readable
        robot.send_action(action)
        assert len(fake_bimanual.sent) == 1
    assert machine.state is State.FAULT_LATCHED
    ticks = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(ticks) == LIVENESS.motor_absent_fault_ticks + 1
    assert all(t["t_send_start"] is None and t["a_clamped"] == {} for t in ticks[1:])
    assert all("HOLD_READ_FAIL" in t["flags"] for t in ticks[1:])
    monkeypatch.setattr(bus, "sync_read", original)
    robot.get_observation()
    resume_session(machine, State.TELEOP_RECORD, GUARDS)
    with pytest.raises(RuntimeError, match="bus read failed"):
        robot.resume()
    robot.send_action(action)
    assert len(fake_bimanual.sent) == 1
    sidecar.close_sidecar()


def test_bus_loss_keeps_the_hold_bound_without_writing_goals(tmp_path, fake_bimanual):
    robot, machine, _ = session(tmp_path, fake_bimanual)
    robot.send_action(dict(fake_bimanual.positions))
    fake_bimanual.obs_error = ConnectionError("one failed read")
    robot.get_observation()
    fake_bimanual.obs_error = None
    for _ in range(LIMITS.ticks(LIMITS.hold.max_s)):
        robot.get_observation()
        robot.hold_tick()
    assert machine.state is State.PARKING
    robot.hold_tick()
    assert machine.state is State.HOLD
    assert len(fake_bimanual.sent) == 1


def test_runtime_clamp_warning_clears_only_after_its_window_empties(tmp_path, fake_bimanual):
    from kedalion.safety.states import Event, Owner

    monitor = LIMITS.clamp_monitor.model_copy(update={"warning_clamped_ticks_in_window": 3})
    limits = LIMITS.model_copy(update={"clamp_monitor": monitor})  # synthetic measured warning
    robot, machine, _ = session(tmp_path, fake_bimanual, limits=limits)
    machine.fire(Event.END_SESSION, Owner.OPERATOR, guards=GUARDS)
    machine.fire(Event.ARM_AUTO, Owner.OPERATOR, guards=GUARDS)
    machine.fire(Event.START_AUTO, Owner.OPERATOR, guards=GUARDS)
    robot.resume()
    for _ in range(3):
        robot.send_action(
            {"left_shoulder_pan.pos": robot.last_applied.get(KEYS[0], 0.0) + 6.0, KEYS[1]: 10.0}
        )
    assert machine.state is State.SOFT_CLAMP_WARNING
    robot.send_action(robot.last_applied)
    assert machine.state is State.SOFT_CLAMP_WARNING
    for _ in range(limits.ticks(monitor.saturation_window_s)):
        robot.send_action(robot.last_applied)
    assert machine.state is State.AUTONOMOUS_SUPERVISED


def test_runtime_clamp_saturation_counts_the_final_cage_slow_target(tmp_path, fake_bimanual):
    robot, machine, _ = session(tmp_path, fake_bimanual, cage_check=lambda target: "SLOW")
    send = fake_bimanual.send_action

    def follow(action):
        fake_bimanual.positions.update(action)
        return send(action)

    fake_bimanual.send_action = follow
    for _ in range(LIMITS.clamp_monitor.saturation_consecutive_ticks):
        obs = robot.get_observation()
        robot.send_action(obs | {KEYS[0]: obs[KEYS[0]] + 3.0})  # < 5 nominal, > 2.5 SLOW
    assert machine.state is State.HOLD
    assert robot.hold_reason == "CLAMP_SATURATED"
    assert fake_bimanual.sent[-1] == fake_bimanual.sent[-2]


def test_runtime_warning_window_ages_on_ticks_without_a_fresh_action(tmp_path, fake_bimanual):
    from kedalion.safety.states import Event, Owner

    monitor = LIMITS.clamp_monitor.model_copy(update={"warning_clamped_ticks_in_window": 3})
    limits = LIMITS.model_copy(update={"clamp_monitor": monitor})
    robot, machine, _ = session(tmp_path, fake_bimanual, limits=limits)
    machine.fire(Event.END_SESSION, Owner.OPERATOR, guards=GUARDS)
    machine.fire(Event.ARM_AUTO, Owner.OPERATOR, guards=GUARDS)
    machine.fire(Event.START_AUTO, Owner.OPERATOR, guards=GUARDS)
    robot.resume()
    for _ in range(3):
        robot.send_action({KEYS[0]: robot.last_applied.get(KEYS[0], 0.0) + 6.0, KEYS[1]: 10.0})
    assert machine.state is State.SOFT_CLAMP_WARNING
    robot.idle()
    for _ in range(limits.ticks(monitor.saturation_window_s)):
        robot.hold_tick()
    assert machine.state is State.AUTONOMOUS_SUPERVISED


def test_measured_tracking_error_holds_against_previous_sent_goal(tmp_path, fake_bimanual):
    limits = LIMITS.model_copy(
        update={"tracking_error": dict.fromkeys((k.removesuffix(".pos") for k in KEYS), 1.5)}
    )
    robot, machine, _ = session(tmp_path, fake_bimanual, limits=limits)
    robot.send_action({KEYS[0]: 5.0, KEYS[1]: 10.0})
    assert machine.state is State.TELEOP_RECORD  # a new proposal is not tracking error
    fake_bimanual.positions[KEYS[0]] = 3.5
    robot.get_observation()
    assert machine.state is State.TELEOP_RECORD  # exact bound
    fake_bimanual.positions[KEYS[0]] = 3.4
    robot.get_observation()
    robot.send_action({KEYS[0]: 20.0, KEYS[1]: 10.0})
    assert machine.state is State.HOLD and robot.hold_reason == "TRACKING_ERROR"
    assert robot.last_applied[KEYS[0]] == 5.0


def test_mode_entry_refreshes_the_measured_per_motor_caps(tmp_path, fake_bimanual):
    measured = {
        mode: {k.removesuffix(".pos"): value for k in KEYS}
        for mode, value in (("TELEOP", 2.0), ("AUTONOMOUS", 1.2), ("PARK", 0.4), ("RECOVERY", 0.4))
    }
    robot, machine, _ = session(
        tmp_path, fake_bimanual, limits=LIMITS.model_copy(update={"measured_caps": measured})
    )
    robot.send_action({KEYS[0]: 10.0, KEYS[1]: 10.0})
    assert robot.last_applied[KEYS[0]] == 2.0
    robot._mode_change(State.AUTONOMOUS_SUPERVISED)
    assert robot.caps[KEYS[0]] == 1.2
