"""A newly observed camera fault must be checked before the next queued command."""

from pathlib import Path

import numpy as np

from kedalion.bringup.config import Block1Config
from kedalion.bringup.policy_feed import PolicyFeed
from kedalion.bringup.supervision import Supervisor, SupervisorConfig
from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig, LivenessMonitor, Reaction
from kedalion.safety.machine import SupervisorMachine
from kedalion.safety.states import State

ROOT = Path(__file__).resolve().parents[3]


def session(fake, fakes):
    live = LivenessConfig.from_yaml(ROOT / "configs/safety/liveness.yaml")
    limits = LimitsConfig.from_yaml(ROOT / "configs/safety/limits.yaml")
    config = SupervisorConfig.from_yaml(ROOT / "configs/safety/supervisor.yaml")
    clock = fakes[0](1_000_000_000 // live.loop_hz)
    camera = fake.cameras["wrist_left"]
    camera.latest_frame = np.zeros((8, 8, 3), dtype=np.uint8)
    camera.latest_timestamp = 0.0
    side = SidecarRobot(fake, 30, 30, ["Present_Temperature"], clock=clock)
    supervisor = Supervisor(SupervisorMachine(State.TELEOP_RECORD), config, limits, live)
    monitor = LivenessMonitor(live)
    robot = GuardedRobot(
        side,
        {k: 3.0 for k in fake.action_features},
        supervisor=supervisor,
        liveness=monitor,
        clock=clock,
        slot_ns=supervisor.slot_ns,
    )
    link = fakes[1](clock, {"left_shoulder_pan.pos": 1.0, "left_gripper.pos": 10.0})
    block = Block1Config.from_yaml(ROOT / "configs/bringup/block1.yaml")
    feed = PolicyFeed(
        link,
        supervisor,
        ranges={"left_shoulder_pan.pos": (-90, 90), "left_gripper.pos": (0, 100)},
        refill_at=12,
        grace_ticks=30,
        blend=block.policy_feed.blend,
    )
    feed.step(robot)
    return clock, camera, side, robot, feed, monitor


def test_current_stale_frame_holds_before_a_queued_target_is_sent(fake_bimanual, policy_fakes):
    clock, camera, side, robot, feed, _ = session(fake_bimanual, policy_fakes)
    clock.now += 6 * clock.slot  # newly observed age >150 ms; previous completed age was zero
    feed.step(robot)
    assert robot.liveness_reaction == Reaction.HOLD
    assert robot.state == State.HOLD
    assert side.last_tick["a_raw"]["left_shoulder_pan.pos"] == 1.0
    assert side.last_tick["a_clamped"]["left_shoulder_pan.pos"] == 0.0


def test_current_missing_timestamp_faults_before_a_queued_target_is_sent(
    fake_bimanual, policy_fakes
):
    clock, camera, side, robot, feed, _ = session(fake_bimanual, policy_fakes)
    clock.tick()
    camera.latest_timestamp = None
    camera.latest_frame = None
    feed.step(robot)
    assert robot.liveness_reaction == Reaction.FAULT
    assert robot.state == State.FAULT_LATCHED
    assert side.last_tick["a_clamped"]["left_shoulder_pan.pos"] == 0.0


def test_fresh_observation_leaves_skip_band_without_an_extra_tick(fake_bimanual, policy_fakes):
    clock, camera, _, robot, feed, _ = session(fake_bimanual, policy_fakes)
    clock.now += 3 * clock.slot
    feed.step(robot)
    assert robot.liveness_reaction == Reaction.SKIP_INFERENCE
    clock.tick()
    camera.latest_timestamp = clock() / 1e9
    feed.step(robot)
    assert robot.liveness_reaction == Reaction.NONE
    assert robot.state == State.TELEOP_RECORD


def test_completed_loop_overrun_is_still_observed_with_current_camera(fake_bimanual, policy_fakes):
    clock, camera, side, robot, feed, monitor = session(fake_bimanual, policy_fakes)
    for _ in range(3):
        clock.tick()
        camera.latest_timestamp = clock() / 1e9
        side.last_tick["t_send_end"] = side.last_tick["t_loop_start"] + 2 * clock.slot
        feed.step(robot)
    assert robot.state == State.HOLD
    assert monitor.reasons == ("DEADLINE_MISS:slot_overruns",)
