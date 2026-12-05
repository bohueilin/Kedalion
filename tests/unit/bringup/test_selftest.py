from pathlib import Path

import pytest

from kedalion.bringup.limits import caps_for_mode
from kedalion.bringup.policy_feed import PolicyFeed
from kedalion.bringup.selftest import (
    cage_probe,
    chunk_trial,
    death_trial,
    injection_lines,
    missed_count,
    relay_trial,
    stall_trial,
    thermal_trial,
)
from kedalion.bringup.supervision import Supervisor, SupervisorConfig, open_session
from kedalion.gates.promotion import InjectionRecord
from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
from kedalion.lerobot_adapters.selftest import run_cage_chunks, run_deaths, run_stalls
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig
from kedalion.safety.machine import FAULT_CLEARED, READY_GUARDS, SupervisorMachine
from kedalion.safety.states import State

REPO = Path(__file__).resolve().parents[3]
LIVENESS = LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml")
CFG = SupervisorConfig.from_yaml(REPO / "configs/safety/supervisor.yaml")
GUARDS = dict.fromkeys(READY_GUARDS | {FAULT_CLEARED}, True)
SLOT = 1_000_000_000 // LIVENESS.loop_hz
MISS = LIVENESS.policy_deadline_miss_ticks
GRACE = round(CFG.policy_grace_s * LIVENESS.loop_hz)
HOLD_STILL = {"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0}
RANGES = {"left_shoulder_pan.pos": (-90.0, 90.0), "left_gripper.pos": (0.0, 100.0)}


def test_row4_and_row7_scoring_rules():
    rule = {"miss_ticks": MISS, "max_latency": 2, "seed": 1, "injection_class": "deadline_watchdog"}
    # request at tick 10 with 12 actions committed: first empty tick 23, deadline 25
    assert not stall_trial(3, 10, 12, [23, 24, 25], [{"tick": 25, "state": "HOLD"}], **rule)[
        "missed"
    ]
    assert stall_trial(3, 10, 12, [23, 24, 25], [{"tick": 24, "state": "HOLD"}], **rule)["missed"]
    assert stall_trial(3, 10, 12, [23, 24, 25], [{"tick": 28, "state": "HOLD"}], **rule)["missed"]
    assert stall_trial(3, 10, 12, [15], [{"tick": 25, "state": "HOLD"}], **rule)["missed"]
    assert not stall_trial(2, 10, 12, [23, 24], [], **rule)["missed"]
    held = [{"tick": 27, "state": "HOLD"}, {"tick": 55, "state": "FAULT_LATCHED"}]
    death = {"miss_ticks": MISS, "max_latency": 2, "seed": 1, "grace_ticks": GRACE}
    assert not death_trial(10, 14, [25], held, **death, torque_on_after=True)["missed"]
    assert death_trial(10, 14, [25], held, **death, torque_on_after=False)["missed"]
    assert death_trial(10, 14, [20], held, **death, torque_on_after=True)["missed"]
    assert missed_count([{"missed": True}, {"missed": False}], minimum=2) == 1
    assert missed_count([{"missed": False}], minimum=20) == 19  # Table 8e: >= 20 per transition
    row4 = [{"missed": False, "stall_ticks": 3}] * 20
    assert missed_count(row4, 20, "stall_ticks", [1, 2, 3, 15]) == 60


def test_row7_rejects_fault_before_configured_grace():
    reactions = [{"tick": 27, "state": "HOLD"}, {"tick": 24 + GRACE - 1, "state": "FAULT_LATCHED"}]
    assert death_trial(
        10,
        14,
        [25],
        reactions,
        miss_ticks=MISS,
        max_latency=2,
        seed=1,
        torque_on_after=True,
        grace_ticks=GRACE,
    )["missed"]


def test_row7_rejects_fault_after_configured_grace_and_latency():
    reactions = [
        {"tick": 27, "state": "HOLD"},
        {"tick": 24 + GRACE + 3, "state": "FAULT_LATCHED"},
    ]
    assert death_trial(
        10,
        14,
        [25],
        reactions,
        miss_ticks=MISS,
        max_latency=2,
        seed=1,
        torque_on_after=True,
        grace_ticks=GRACE,
    )["missed"]


def test_row8_and_row9_scoring_rules():
    assert not relay_trial(
        0, 11 * 10**9, t_last_readable_ns=10 * 10**9, park_budget_s=10.0, landed_on_pad=True, seed=1
    )["missed"]
    assert relay_trial(
        0, 3 * 10**9, t_last_readable_ns=2 * 10**9, park_budget_s=10.0, landed_on_pad=True, seed=1
    )["missed"]
    parked = [
        {"tick": 5, "state": "PARKING", "reason": "TEMP_HI:left/elbow_flex=28"},
        {"tick": 80, "state": "PARKED", "reason": "AT_REST"},
    ]
    assert not thermal_trial(parked, park_c=27.0, seed=1)["missed"]
    assert thermal_trial(parked[:1], park_c=27.0, seed=1)["missed"]


def guarded(tmp_path, fake_bimanual, policy_fakes, *, slot=SLOT, **robot_kwargs):
    clock_class, link_class = policy_fakes
    clock = clock_class(slot)
    machine = SupervisorMachine(log_path=tmp_path / "transitions.jsonl")
    open_session(machine, State.TELEOP_RECORD, GUARDS)
    limits = LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml")
    supervisor = Supervisor(machine, CFG, limits, LIVENESS)
    keys = list(fake_bimanual.action_features)
    caps = caps_for_mode(REPO / "configs/safety/limits.yaml", "TELEOP", keys)
    robot = GuardedRobot(fake_bimanual, caps, supervisor=supervisor, clock=clock, **robot_kwargs)
    robot.ready_registers_match = lambda: True

    def new_feed():
        link = link_class(clock, HOLD_STILL)
        return PolicyFeed(  # hold-still chunks: blending identical actions changes nothing
            link, supervisor, ranges=RANGES, refill_at=12, grace_ticks=GRACE, blend=None
        )

    return robot, supervisor, new_feed, clock


def test_row4_stall_plays_the_chunk_on_and_holds_only_past_two_empty_ticks(
    tmp_path, fake_bimanual, policy_fakes
):
    robot, supervisor, new_feed, clock = guarded(tmp_path, fake_bimanual, policy_fakes)
    schedule = [(k, "deadline_watchdog") for k in (1, 2, 3)] + [(15, "inference_stall")]
    trials = run_stalls(
        robot,
        supervisor,
        new_feed(),
        GUARDS,
        schedule,
        slot_s=SLOT / 1e9,
        wait=clock.tick,
        max_latency=2,
        seed=7,
    )
    assert [(t["stall_ticks"], t["empty_ticks"], t["reaction"]) for t in trials] == [
        (1, 1, None),
        (2, 2, None),
        (3, 3, "HOLD"),
        (15, 16, "HOLD"),  # the 500 ms chunk arrives wholly in the past and is dropped
    ]
    assert all(t["played_on"] and not t["missed"] for t in trials)
    assert all(t["reaction_tick"] == t["deadline_tick"] for t in trials if t["reaction"])
    lines = injection_lines(trials)
    assert [line["injection_class"] for line in lines] == ["deadline_watchdog", "inference_stall"]
    assert all(InjectionRecord.model_validate(line) for line in lines)
    assert {s["left_shoulder_pan.pos"] for s in fake_bimanual.sent} == {0.0}  # hold still


def test_resume_rechecks_current_registers_read_only_before_every_ready(
    tmp_path, fake_bimanual, policy_fakes, monkeypatch
):
    import sys
    from types import SimpleNamespace

    import pytest

    from kedalion.bringup.session_registers import SessionModes
    from kedalion.bringup.supervision import Level
    from kedalion.hardware.bus import FakeBus
    from kedalion.lerobot_adapters.selftest import _resume
    from kedalion.safety.machine import GuardFailed
    from kedalion.safety.registers import RegisterManifest

    monkeypatch.setitem(sys.modules, "serial", SimpleNamespace(Serial=None))
    monkeypatch.setitem(sys.modules, "serial.tools", SimpleNamespace(list_ports=None))
    from kedalion.lerobot_adapters import guarded_session

    manifest = RegisterManifest(
        role="follower",
        expected={"shoulder_pan": {"P_Coefficient": 16, "Min_Position_Limit": 100}},
    )
    modes = SessionModes(
        {"TELEOP": {"Acceleration": 254, "Goal_Velocity": 341, "Torque_Limit": 800}}
    )

    class RawBus(FakeBus):
        def sync_read(self, register, motors, *, normalize):
            assert normalize is False
            return super().sync_read(register, motors)

    registers = {
        "P_Coefficient": 16,
        "Min_Position_Limit": 100,
        "Acceleration": 254,
        "Goal_Velocity": 341,
        "Torque_Limit": 800,
    }
    buses = {
        side: RawBus({r: {"shoulder_pan": v} for r, v in registers.items()})
        for side in ("follower_left", "follower_right")
    }
    monkeypatch.setattr(guarded_session, "follower_buses", lambda inner: buses)
    monkeypatch.setattr(guarded_session, "_manifest", lambda root, name: manifest)
    monkeypatch.setattr(SessionModes, "from_yaml", classmethod(lambda cls, path: modes))
    robot, supervisor, _, _ = guarded(tmp_path, fake_bimanual, policy_fakes)
    robot.ready_registers_match = lambda: guarded_session.registers_match(
        REPO, fake_bimanual, "TELEOP"
    )
    for register in ("P_Coefficient", "Min_Position_Limit", "Torque_Limit"):
        supervisor.react(Level.HOLD, "test hold", 0)
        _resume(robot, supervisor, GUARDS)
        assert supervisor.state is State.TELEOP_RECORD
        supervisor.react(Level.HOLD, "test hold", 0)
        buses["follower_right"].registers[register]["shoulder_pan"] += 1
        with pytest.raises(GuardFailed, match="registers_match_manifest"):
            _resume(robot, supervisor, GUARDS)
        assert supervisor.state is State.HOLD
        buses["follower_right"].registers[register]["shoulder_pan"] -= 1
    assert all(bus.calls and all(c[0] == "read" for c in bus.calls) for bus in buses.values())


@pytest.mark.parametrize("slot", [SLOT, SLOT + 1])
def test_row7_policy_death_drains_holds_then_latches_never_torque_off(
    tmp_path, fake_bimanual, policy_fakes, slot
):
    robot, supervisor, new_feed, clock = guarded(tmp_path, fake_bimanual, policy_fakes, slot=slot)
    trials = run_deaths(
        robot,
        supervisor,
        new_feed,
        GUARDS,
        [3, 5],
        wait=clock.tick,
        torque_on=lambda: True,
        max_latency=2,
        seed=11,
        grace_ticks=GRACE,
    )
    assert [(t["played_on"], t["missed"]) for t in trials] == [(True, False), (True, False)]
    assert all(t["hold_tick"] == t["deadline_tick"] < t["fault_tick"] for t in trials)


def test_relay_timeout_completion_cannot_prove_minimum_power_duration():
    assert relay_trial(0, 10_050_000_000, park_budget_s=10.0, landed_on_pad=True, seed=1)["missed"]
    assert relay_trial(
        0,
        10_050_000_000,
        t_last_readable_ns=9_990_000_000,
        park_budget_s=10.0,
        landed_on_pad=True,
        seed=1,
    )["missed"]


def test_relay_poll_needs_all_absent_and_retains_last_live_lower_bound():
    from kedalion.lerobot_adapters import selftest

    readings = {
        "left": iter([True, None, False]),
        "right": iter([True, False, False]),
    }
    timestamps = iter(range(12))
    lower, upper, trace = selftest._relay_poll(
        {"left": "left", "right": "right"},
        read=lambda bus, readings=readings: {"ok": next(readings[bus])},
        clock=lambda timestamps=timestamps: next(timestamps),
    )
    assert (lower, upper) == (0, 11)
    assert [r["ok"] for r in trace] == [True, True, None, False, False, False]
    assert [r["t0"] for r in trace] == [0, 2, 4, 6, 8, 10]


def test_selftest_close_releases_at_parked_before_disconnect_and_relay_stop():
    from types import SimpleNamespace

    from kedalion.lerobot_adapters.selftest import _close

    calls = []
    robot = SimpleNamespace(
        hold_tick=lambda: calls.append("release"),
        disconnect=lambda: calls.append("disconnect"),
    )
    _close(
        robot,
        SimpleNamespace(state=State.PARKED),
        SimpleNamespace(close=lambda: calls.append("relay stop")),
        None,
    )
    assert calls == ["release", "disconnect", "relay stop"]


def test_relay_poll_refuses_missing_live_proof_or_revival():
    from kedalion.lerobot_adapters import selftest

    for left, right in (
        ([False], [False]),
        ([True, False, True, False], [True, True, False, False]),
    ):
        readings = {"left": iter(left), "right": iter(right)}
        timestamps = iter(range(4 * len(left)))
        lower, _, _ = selftest._relay_poll(
            {"left": "left", "right": "right"},
            read=lambda bus, readings=readings: {"ok": next(readings[bus])},
            clock=lambda timestamps=timestamps: next(timestamps),
        )
        assert lower is None


def test_row3_cage_probe_and_chunk_scoring():
    caps = {"left_shoulder_pan.pos": 5.0, "left_gripper.pos": 5.0}  # TELEOP caps (Table 8a S6)

    def cage(target):
        return "HOLD" if target["left_shoulder_pan.pos"] > 12.0 else "OK"

    probe = cage_probe(HOLD_STILL, cage, RANGES, caps, 25, seed=3)
    assert (probe["key"], probe["direction"], probe["hold_index"]) == (
        "left_shoulder_pan.pos",
        1,
        2,
    )
    pans = [action["left_shoulder_pan.pos"] for action in probe["actions"]]
    assert pans[:4] == [5.0, 10.0, 15.0, 15.0] and len(pans) == 25
    with pytest.raises(ValueError, match="no out-of-cage chunk"):
        cage_probe(HOLD_STILL, lambda target: "OK", RANGES, caps, 25, seed=3)
    with pytest.raises(ValueError, match="start pose gets a cage HOLD"):
        cage_probe(HOLD_STILL, lambda target: "HOLD", RANGES, caps, 25, seed=3)

    def tick(n, pan, *flags):
        return {"tick": n, "a_clamped": {"left_shoulder_pan.pos": pan}, "flags": list(flags)}

    held = [tick(9, 0.0), tick(10, 0.0, "HOLD_CAGE_HIT"), tick(11, 0.0, "HOLD_CAGE_HIT")]
    assert chunk_trial(9, 10, held, max_latency=1, seed=4)["reaction_tick"] == 10
    written = [tick(9, 0.0), tick(10, 5.0), tick(11, 5.0, "HOLD_CAGE_HIT")]
    assert chunk_trial(9, 10, written, max_latency=1, seed=4)["missed"]  # reached the write
    late = [tick(9, 0.0), tick(10, 0.0), tick(11, 0.0), tick(12, 0.0, "HOLD_CAGE_HIT")]
    assert chunk_trial(9, 10, late, max_latency=1, seed=4)["missed"]  # Table 8e row 3: 1 tick
    assert chunk_trial(9, None, held, max_latency=1, seed=4)["missed"]  # never arrived


def sidecar_ticks(fake):
    """SidecarRobot's raw tick on the fake: GuardedRobot's flags from note(), the sent target."""
    send, noted = fake.send_action, []

    def note(raw=None, flags=()):
        noted[:] = list(flags)

    def send_action(action):
        sent = send(action)
        fake.last_tick = {"tick": len(fake.sent) - 1, "flags": list(noted), "a_clamped": sent}
        return sent

    fake.note, fake.send_action, fake.last_tick = note, send_action, None


def test_row3_out_of_cage_chunks_are_rejected_before_the_sync_write(
    tmp_path, fake_bimanual, policy_fakes
):
    sidecar_ticks(fake_bimanual)

    def cage(target):
        return "HOLD" if target["left_shoulder_pan.pos"] > 12.0 else "OK"

    robot, supervisor, new_feed, clock = guarded(
        tmp_path, fake_bimanual, policy_fakes, cage_check=cage
    )
    trials = run_cage_chunks(
        robot,
        supervisor,
        new_feed(),
        GUARDS,
        [5, 6, 7],
        wait=clock.tick,
        max_latency=1,
        n_actions=25,
    )
    assert [(t["missed"], t["written"], t["reaction"]) for t in trials] == [
        (False, False, "HOLD")
    ] * 3
    assert all(t["reaction_tick"] == t["deadline_tick"] == t["request_tick"] + 1 for t in trials)
    assert [t["refused"] for t in trials] == [["CAGE_HIT:chunk action 1"]] * 3
    keys = ("injection_class", "seed", "deadline_tick", "reaction_tick", "reaction")
    assert all(InjectionRecord.model_validate({k: t[k] for k in keys}) for t in trials)
    assert {s["left_shoulder_pan.pos"] for s in fake_bimanual.sent} == {0.0}  # never written


def test_row3_ends_when_the_policy_process_never_asks_for_the_probe(
    tmp_path, fake_bimanual, policy_fakes
):
    sidecar_ticks(fake_bimanual)

    def cage(target):
        return "HOLD" if target["left_shoulder_pan.pos"] > 12.0 else "OK"

    robot, supervisor, new_feed, clock = guarded(
        tmp_path, fake_bimanual, policy_fakes, cage_check=cage
    )
    feed = new_feed()

    def wait():  # the policy process dies once its first chunk is committed
        clock.tick()
        if feed.queue.commits:
            feed.link.kill()

    with pytest.raises(RuntimeError, match="no refill request for the probe"):
        run_cage_chunks(
            robot, supervisor, feed, GUARDS, [5], wait=wait, max_latency=1, n_actions=25
        )
    assert {s["left_shoulder_pan.pos"] for s in fake_bimanual.sent} == {0.0}  # never written


def test_row3_chunk_keeps_engine_of_its_capture(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace

    from kedalion.lerobot_adapters import selftest
    from kedalion.sim.engine import engine_record

    robot = SimpleNamespace(cage=lambda _: "OK", get_observation=lambda: {}, action_features=())
    supervisor = SimpleNamespace(liveness=LIVENESS)
    monkeypatch.setattr(
        selftest, "_open", lambda *a, **kw: (robot, supervisor, {}, None, None, None)
    )
    monkeypatch.setattr(
        selftest, "_stub_feed", lambda *a: SimpleNamespace(link=SimpleNamespace(close=lambda: None))
    )
    monkeypatch.setattr(
        selftest, "_on_clock", lambda *a: [{"row": 3, "kind": "chunk", "missed": False}]
    )
    monkeypatch.setattr(selftest, "_close", lambda *a: None)
    assert selftest.cage_chunk(SimpleNamespace(root=REPO, work_dir=tmp_path, seed=0)) == 0
    assert json.loads((tmp_path / "trials.jsonl").read_bytes())["engine"] == engine_record()


@pytest.mark.parametrize("command", ["stall", "slew", "cage_chunk"])
def test_policy_reap_error_still_attempts_session_close(monkeypatch, tmp_path, command):
    import sys
    from contextlib import nullcontext
    from types import SimpleNamespace
    from unittest.mock import Mock

    from kedalion.lerobot_adapters import selftest

    policy = Mock()
    policy.close.side_effect = TimeoutError("policy reap timed out")
    session_close = Mock(side_effect=OSError("session close failure"))
    supervisor = SimpleNamespace(liveness=LIVENESS)
    robot, link = Mock(), SimpleNamespace(paused=nullcontext)
    monkeypatch.setattr(
        selftest, "_open", lambda *a, **kw: (robot, supervisor, {}, link, None, None)
    )
    monkeypatch.setattr(selftest, "_close", session_close)
    monkeypatch.setattr(selftest, "_still", lambda robot: {})
    monkeypatch.setattr(selftest, "_stub_feed", lambda *a: SimpleNamespace(link=policy))
    monkeypatch.setattr(selftest, "_on_clock", lambda *a: [])
    monkeypatch.setattr("kedalion.bringup.policy_link.PolicyLink", lambda *a: policy)
    monkeypatch.setitem(
        sys.modules,
        "kedalion.lerobot_adapters.kedalion_guarded",
        SimpleNamespace(follower_ranges=lambda root: {}),
    )
    args = SimpleNamespace(root=REPO, work_dir=tmp_path, seed=1, profile="TELEOP")
    with pytest.raises(TimeoutError, match="policy reap timed out") as exc:
        getattr(selftest, command)(args)
    session_close.assert_called_once_with(robot, supervisor, link, None)
    assert "session close failure" in " ".join(exc.value.__notes__)
