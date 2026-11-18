import json
import math
from pathlib import Path

import pytest

from kedalion.bringup.config import Block1Config, PolicyFeedSettings
from kedalion.bringup.limits import caps_for_mode
from kedalion.bringup.policy_feed import ChunkQueue, PolicyFeed, screen_chunk
from kedalion.bringup.supervision import Supervisor, SupervisorConfig, open_session
from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig
from kedalion.safety.machine import FAULT_CLEARED, READY_GUARDS, SupervisorMachine
from kedalion.safety.states import State

REPO = Path(__file__).resolve().parents[3]
LIMITS = LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml")
LIVENESS = LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml")
SLOT = 1_000_000_000 // LIVENESS.loop_hz
HOLD_STILL = {"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0}  # the fake's pose
RANGES = {"left_shoulder_pan.pos": (-90.0, 90.0), "left_gripper.pos": (0.0, 100.0)}
CAPS = {"left_shoulder_pan.pos": 5.0, "left_gripper.pos": 5.0}  # TELEOP caps (Table 8a S6)
FEED = Block1Config.from_yaml(REPO / "configs/bringup/block1.yaml").policy_feed


def test_shipped_policy_feed_settings():
    cfg = Block1Config.from_yaml(REPO / "configs/bringup/block1.yaml")
    feed = cfg.policy_feed
    assert feed.n_action_steps == 25  # Table 4a lab value
    assert (feed.computation_s, feed.constraint_s, feed.switch_interval_s) == (0.002, 0.005, 5e-4)
    assert int(cfg.chunk_inference.budget_factor * feed.n_action_steps) == 12  # refill at 12


def test_queue_commits_by_tick_and_a_newer_chunk_replaces_the_rest():
    queue = ChunkQueue()
    assert queue.commit(10, [{"a": float(j)} for j in range(25)], now=13) == 22
    assert queue.pop(12) is None and queue.pop(13) == {"a": 3.0}
    assert queue.remaining(13) == 21
    queue.commit(20, [{"a": 100.0 + j} for j in range(5)], now=21)
    assert queue.pop(21) == {"a": 101.0} and queue.remaining(21) == 3
    assert queue.pop(30) is None and queue.remaining(30) == 0


def chunk(values):
    return [{"left_shoulder_pan.pos": v, "left_gripper.pos": 10.0} for v in values]


def screen(actions, cage=None):
    window = LIMITS.ticks(LIMITS.clamp_monitor.saturation_window_s)
    return screen_chunk(actions, HOLD_STILL, CAPS, RANGES, LIMITS.clamp_monitor, window, cage)


def test_screen_accepts_chunks_inside_the_limits():
    assert screen(chunk([2.0 * j for j in range(25)])) == []  # within the 5 deg/tick cap
    assert screen(chunk([40.0] * 25)) == []  # clamped 7 ticks while |a - q| decreases


def test_screen_refuses_bad_keys_values_ranges_and_cage_holds():
    assert screen([{"left_shoulder_pan.pos": 1.0}])[0].startswith("CHUNK_INVALID:action 0")
    assert screen(chunk([float("nan")]))[0].startswith("CHUNK_INVALID:action 0")
    out_of_range = "CAGE_HIT:chunk action 1 left_shoulder_pan.pos=95.0 range"
    assert screen(chunk([0.0, 95.0])) == [out_of_range]

    def cage(target):
        return "HOLD" if target["left_shoulder_pan.pos"] == 3.0 else "OK"

    assert screen(chunk([1.0, 2.0, 3.0]), cage) == ["CAGE_HIT:chunk action 2"]


def test_screen_refuses_a_chunk_that_saturates_the_clamp():
    runaway = chunk([8.0 * (j + 1) for j in range(11)])  # |a - q| grows on every clamped tick
    assert screen(runaway) == ["CLAMP_SATURATED:chunk action 9 run 10"]
    far = chunk([85.0] * 25)  # converging, but clamped on 16 of the ticks of 1 s
    assert screen(far) == ["CLAMP_SATURATED:chunk action 15 16 clamped in 1 s"]


def session(tmp_path, fake_bimanual, policy_fakes, blend=FEED.blend, **robot_kwargs):
    clock_class, link_class = policy_fakes
    clock = clock_class(SLOT)
    machine = SupervisorMachine(log_path=tmp_path / "transitions.jsonl")
    open_session(machine, State.TELEOP_RECORD, dict.fromkeys(READY_GUARDS | {FAULT_CLEARED}, True))
    cfg = SupervisorConfig.from_yaml(REPO / "configs/safety/supervisor.yaml")
    supervisor = Supervisor(machine, cfg, LIMITS, LIVENESS)
    keys = list(fake_bimanual.action_features)
    caps = caps_for_mode(REPO / "configs/safety/limits.yaml", "TELEOP", keys)
    robot = GuardedRobot(fake_bimanual, caps, supervisor=supervisor, clock=clock, **robot_kwargs)
    link = link_class(clock, HOLD_STILL)
    grace = round(cfg.policy_grace_s * LIVENESS.loop_hz)
    feed = PolicyFeed(link, supervisor, ranges=RANGES, refill_at=12, grace_ticks=grace, blend=blend)
    return robot, supervisor, link, feed


def run(feed, robot, n, stall=None):
    steps = []
    for _ in range(n):
        steps.append(feed.step(robot, stall))
        feed.link.clock.tick()
    return steps


def reactions(supervisor):
    return [(r["tick"], r["state"]) for r in supervisor.reactions]


def test_the_committed_chunk_plays_and_refills_below_the_threshold(
    tmp_path, fake_bimanual, policy_fakes
):
    robot, supervisor, link, feed = session(tmp_path, fake_bimanual, policy_fakes)
    steps = run(feed, robot, 40)
    assert [s.played for s in steps] == [False] + [True] * 39  # tick 0 waits for the first chunk
    assert link.requests == [0, 12, 24, 36] and reactions(supervisor) == []
    assert {s["left_shoulder_pan.pos"] for s in fake_bimanual.sent} == {0.0}


def test_each_fed_tick_records_whether_it_requested_a_refill(
    tmp_path, fake_bimanual, policy_fakes, step_clock
):
    # F-05: the request is made between t_loop_start and t_send_end, so the sidecar has to say
    # which ticks carried one before per-class latency can be reported from a rollout.
    from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot

    side = SidecarRobot(fake_bimanual, 1, 30, ["Present_Temperature"], clock=step_clock)
    path = tmp_path / "rollout_000000.jsonl"
    side.open_sidecar(path, "rollout", 0)
    robot, _, link, feed = session(tmp_path, side, policy_fakes)
    steps = run(feed, robot, 14)
    ticks = [json.loads(line) for line in path.read_text().splitlines()]
    assert [t["tick"] for t in ticks] == [s.tick for s in steps]
    assert [t["refill_requested"] for t in ticks] == [s.requested for s in steps]
    assert [t["tick"] for t in ticks if t["refill_requested"]] == link.requests == [0, 12]


def test_arrival_timing_uses_delivery_tick_and_actual_poll(
    tmp_path, fake_bimanual, policy_fakes, step_clock
):
    from kedalion.bringup.eval_bundle import rollout_timing, timing_observations
    from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot

    side = SidecarRobot(fake_bimanual, 5, 30, ["Present_Temperature"], clock=step_clock)
    path = tmp_path / "rollout.jsonl"
    side.open_sidecar(path, "rollout", 0)
    robot, _, _, feed = session(tmp_path, side, policy_fakes)
    steps = run(feed, robot, 5, stall=lambda _: 2.5 * SLOT / 1e9)
    robot.get_observation()
    robot.hold_tick()  # cleanup tick 5 polls Status, outside PolicyFeed
    ticks = [json.loads(line) for line in path.read_text().splitlines()]
    assert [s.tick for s in steps if s.arrived is not None] == [3]
    assert [t["tick"] for t in ticks[:5] if t["chunk_arrived"]] == [3]
    assert ticks[0]["refill_requested"]
    assert ticks[1]["refill_attempted"] and not ticks[1]["refill_requested"]
    assert [t["tick"] for t in ticks if t["poll_attempted"]] == [0, 5]
    assert "chunk_arrived" not in ticks[5]
    timing = rollout_timing(ticks)
    assert rollout_timing(timing_observations(ticks)) == timing
    assert {k: v["n"] for k, v in timing["arrival"]["classes"].items()} == {
        "plain": 3,
        "arrival": 1,
        "poll": 1,
        "both": 0,
    }
    assert timing["arrival"]["unknown"]["no_arrival_mark"] == 1
    assert timing["arrival"]["classes"]["both"]["p99_ms"] is None


def test_refused_delivery_and_failed_poll_are_marked(
    tmp_path, fake_bimanual, policy_fakes, step_clock
):
    from kedalion.bringup.eval_bundle import rollout_timing
    from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot

    side = SidecarRobot(fake_bimanual, 1, 30, ["Present_Temperature"], clock=step_clock)
    path = tmp_path / "fault.jsonl"
    side.open_sidecar(path, "rollout", 0)
    robot, _, link, feed = session(tmp_path, side, policy_fakes)
    link.target = {"left_shoulder_pan.pos": 95.0, "left_gripper.pos": 10.0}
    steps = run(feed, robot, 2)
    assert steps[1].refused
    fake_bimanual.left_arm.bus.fail = True
    fake_bimanual.left_arm.bus.retries = 1
    run(feed, robot, 1)
    ticks = [json.loads(line) for line in path.read_text().splitlines()]
    assert ticks[1]["chunk_arrived"] and ticks[1]["poll_attempted"]
    assert ticks[2]["poll_attempted"] and isinstance(ticks[2]["status_byte"], str)
    assert ticks[2]["t_send_end"] is None
    report = rollout_timing(ticks)["arrival"]
    assert report["classes"]["both"]["n"] == 1
    assert report["unknown"]["no_timing"] == 1


def test_a_stalled_policy_plays_the_chunk_out_then_holds_at_the_deadline(
    tmp_path, fake_bimanual, policy_fakes
):
    robot, supervisor, link, feed = session(tmp_path, fake_bimanual, policy_fakes)
    run(feed, robot, 12)

    def late_by_3(queued):  # the policy wakes 3 ticks after the committed chunk runs out
        return (queued + 3 + 0.5) * SLOT / 1e9

    step = feed.step(robot, late_by_3)
    link.clock.tick()
    assert (step.tick, step.requested, step.queued) == (12, True, 12)
    steps = run(feed, robot, 20)
    assert [s.tick for s in steps if not s.played] == [25, 26, 27]  # ticks 13-24 played on
    assert reactions(supervisor) == [(27, "HOLD")]  # first empty tick 25 + 2 allowed misses


def test_policy_death_drains_the_chunk_holds_then_latches(tmp_path, fake_bimanual, policy_fakes):
    robot, supervisor, link, feed = session(tmp_path, fake_bimanual, policy_fakes)
    run(feed, robot, 5)
    link.kill()  # Table 8e row 7: the committed chunk covers ticks 1-24
    steps = run(feed, robot, 60)
    assert min(s.tick for s in steps if not s.played) == 25
    assert reactions(supervisor) == [(27, "HOLD"), (55, "FAULT_LATCHED")]  # grace 1.0 s
    assert {s["left_shoulder_pan.pos"] for s in fake_bimanual.sent} == {0.0}  # never limp


def test_a_refused_chunk_holds_and_is_never_committed(tmp_path, fake_bimanual, policy_fakes):
    robot, supervisor, link, feed = session(tmp_path, fake_bimanual, policy_fakes)
    link.target = {"left_shoulder_pan.pos": 95.0, "left_gripper.pos": 10.0}
    steps = run(feed, robot, 3)
    assert steps[1].refused == ("CAGE_HIT:chunk action 0 left_shoulder_pan.pos=95.0 range",)
    assert supervisor.state is State.HOLD and feed.queue.commits == 0
    assert {s["left_shoulder_pan.pos"] for s in fake_bimanual.sent} == {0.0}


def test_camera_age_in_the_skip_band_keeps_playing_without_asking(
    tmp_path, fake_bimanual, policy_fakes
):
    class Skip:
        def observe(self, tick):
            return "SKIP_INFERENCE"

    fake_bimanual.last_tick = {"t_loop_start": 0, "t_send_end": 1, "read_error": None}
    robot, supervisor, link, feed = session(tmp_path, fake_bimanual, policy_fakes, liveness=Skip())
    feed.queue.commit(0, [dict(HOLD_STILL) for _ in range(25)], now=0)
    steps = run(feed, robot, 20)
    assert link.requests == [] and all(s.played for s in steps)


def test_no_first_chunk_within_the_grace_latches_the_fault(tmp_path, fake_bimanual, policy_fakes):
    robot, supervisor, link, feed = session(tmp_path, fake_bimanual, policy_fakes)
    link.take = lambda: None  # the policy process accepts the request and never answers
    run(feed, robot, 31)
    assert link.requests == [0] and reactions(supervisor) == [(30, "FAULT_LATCHED")]


def test_shipped_feed_blends_overlapping_chunks_with_lerobots_default_weights():
    assert (FEED.aggregate, FEED.blend) == ("weighted_average", (0.3, 0.7))  # configs.py:30
    assert FEED.model_copy(update={"aggregate": "latest_only"}).blend is None
    with pytest.raises(ValueError, match="sum to 1"):
        PolicyFeedSettings.model_validate(FEED.model_dump() | {"blend_new_weight": 0.8})


def test_queue_blends_the_overlap_and_keeps_the_newer_tail():
    queue = ChunkQueue(FEED.blend)
    queue.commit(0, [{"a": 0.0}] * 10, now=0)  # ticks 0-9
    assert queue.commit(5, [{"a": 10.0}] * 10, now=6) == 9  # ticks 6-14; 6-9 overlap
    w_old, w_new = FEED.blend
    played = [queue.pop(tick)["a"] for tick in range(6, 15)]
    assert played == pytest.approx([w_old * 0.0 + w_new * 10.0] * 4 + [10.0] * 5)


def test_blended_actions_pass_the_limiter_and_the_cage_before_the_write(
    tmp_path, fake_bimanual, policy_fakes
):
    def cage(target):  # holds only the blended value 0.3 x 0 + 0.7 x 10
        return "HOLD" if math.isclose(target["left_shoulder_pan.pos"], 7.0) else "OK"

    robot, supervisor, link, feed = session(tmp_path, fake_bimanual, policy_fakes, cage_check=cage)
    run(feed, robot, 12)  # the first chunk (pan 0) plays; the refill is requested on tick 12
    link.target = {"left_shoulder_pan.pos": 10.0, "left_gripper.pos": 10.0}
    steps = run(feed, robot, 4)
    assert steps[1].refused == () and feed.queue.commits == 2  # the raw chunk passes screening
    sent = [s["left_shoulder_pan.pos"] for s in fake_bimanual.sent]
    assert sent[-4:] == [0.0, 5.0, 5.0, 5.0]  # tick 13: 7.0 clamped to 5; 14: the cage holds 7.0
    assert reactions(supervisor) == [(14, "HOLD")] and max(sent) == 5.0
    assert supervisor.reactions[0]["reason"] == "CAGE_HIT"


def test_runtime_saturation_accumulates_across_accepted_blended_chunks(
    tmp_path, fake_bimanual, policy_fakes
):
    from kedalion.safety.machine import ARMED_GUARDS

    clock_class, link_class = policy_fakes
    clock = clock_class(SLOT)
    machine = SupervisorMachine(log_path=tmp_path / "runtime-clamp.jsonl")
    open_session(
        machine, State.AUTONOMOUS_SUPERVISED, dict.fromkeys(READY_GUARDS | ARMED_GUARDS, True)
    )
    monitor = LIMITS.clamp_monitor.model_copy(update={"warning_clamped_ticks_in_window": 3})
    limits = LIMITS.model_copy(update={"clamp_monitor": monitor})  # synthetic measured warning
    supervisor = Supervisor(
        machine,
        SupervisorConfig.from_yaml(REPO / "configs/safety/supervisor.yaml"),
        limits,
        LIVENESS,
    )
    caps = caps_for_mode(REPO / "configs/safety/limits.yaml", "AUTONOMOUS", HOLD_STILL)
    robot = GuardedRobot(fake_bimanual, caps, supervisor=supervisor, clock=clock)
    original_send = fake_bimanual.send_action

    def follow(action):
        fake_bimanual.positions.update(action)
        return original_send(action)

    fake_bimanual.send_action = follow
    link = link_class(clock, HOLD_STILL)
    original_request = link.request

    def request(tick, payload, stall_s=0.0, probe=None):
        link.target = payload | {"left_shoulder_pan.pos": payload["left_shoulder_pan.pos"] + 24.0}
        return original_request(tick, payload, stall_s, probe)

    link.request = request
    feed = PolicyFeed(
        link,
        supervisor,
        ranges=RANGES,
        refill_at=12,
        grace_ticks=round(supervisor.cfg.policy_grace_s * LIVENESS.loop_hz),
        blend=FEED.blend,
    )
    steps = run(feed, robot, 40)
    assert not any(step.refused for step in steps)  # every chunk passes its own screening
    assert feed.queue.commits >= 2
    assert supervisor.state is State.HOLD
    assert robot.hold_reason == "CLAMP_SATURATED"
    assert any(r["reason"] == "CLAMP_SATURATED" for r in supervisor.reactions)


def test_sidecar_distinguishes_the_selected_queue_revision_from_a_chunk_arrival(
    tmp_path, fake_bimanual, policy_fakes, step_clock
):
    from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot

    side = SidecarRobot(fake_bimanual, 5, 30, ["Present_Temperature"], clock=step_clock)
    path = tmp_path / "rollout.jsonl"
    side.open_sidecar(path, "rollout", 0)
    robot, _, link, feed = session(tmp_path, side, policy_fakes)
    run(feed, robot, 14)
    # Refuse the next incoming refill while an earlier plan still covers this tick.
    link.target = {"left_shoulder_pan.pos": 95.0, "left_gripper.pos": 10.0}
    run(feed, robot, 13)
    robot.get_observation()
    robot.hold_tick()
    ticks = [json.loads(line) for line in path.read_text().splitlines()]
    assert ticks[0]["policy_chunk_seq"] is None
    assert [t["policy_chunk_seq"] for t in ticks[1:13]] == [1] * 12
    assert ticks[13]["chunk_arrived"] and ticks[13]["policy_chunk_seq"] == 2
    assert ticks[25]["chunk_arrived"] and ticks[25]["policy_chunk_seq"] == 2
    assert any(f.startswith("HOLD") for f in ticks[25]["flags"])
    assert "policy_chunk_seq" not in ticks[-1]  # cleanup tick runs outside PolicyFeed
