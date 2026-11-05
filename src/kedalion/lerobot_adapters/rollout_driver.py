"""One supervised rollout slot of the A/A pilot or Stage A, with the decoupled policy process.

`python -m kedalion.lerobot_adapters.rollout_driver --policy-path P --checkpoint-sha256 H
 --repo-id R --dataset-root D --task T --fps F --episode-time-s E --session-dir S
 --session-id ID --supervising-human NAME --armed-guards A [--root .]`; eval_cli run writes this
command and sends its output to a log the operator does not see (blinding).

Design 3.5: this process is the supervisor. KedalionGuarded owns both follower ports and the
goal-write path (energize checks, session bring-up, ARM_AUTO into AUTONOMOUS_SUPERVISED). The ACT
policy runs in a policy process (kedalion.bringup.policy_link with kedalion.lerobot_adapters.
act_policy, ensembling refused), started inside the heartbeat's pause before any servo is
energized; its weights must hash to the sealed digest (Table 8d guard 1) and its chunk length must
equal the policy_feed n_action_steps the row-4 self-test ran with (Table 8d guard 5; Table 8e:
re-run after any change of policy class). The loop is kedalion.bringup.policy_feed.PolicyFeed on
the actuation clock (kedalion.bringup.rt_clock), refilling at chunk_inference.budget_factor x
n_action_steps (Table 5), for episode_time_s or until the machine leaves its streaming states;
every tick adds a dataset frame (the observation and the target sent to the followers) for the
graders' video. At the end of the slot the supervisor's class B reaction (Table 8b: normal
session end) runs the PARK move into a second sidecar file, so the rollout's own sidecar holds
only the policy's ticks; while the rest pose is TBD-measure the move times out to HOLD. Unless
the machine reached PARKED (torque off, Table 8c), the supervising human presses the e-stop
before the followers are disconnected; the prompt goes to the terminal (/dev/tty), not to the
hidden slot log, and repeats until the monitoring contact reads open or the D-08 relay has
dropped. A slot that ran without the Mach time-constraint policy exits 3 (Table 5). The dataset
is never pushed (HF_HUB_OFFLINE=1, no push call).
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from kedalion.bringup.policy_feed import PolicyFeed
from kedalion.bringup.policy_link import PolicyLink
from kedalion.bringup.rt_clock import NS_PER_S, Pacer
from kedalion.bringup.supervision import STREAMING, TORQUE_OFF
from kedalion.safety.states import Event, Owner, State

ACT = "kedalion.lerobot_adapters.act_policy:act_chunks"


def _dataset(args: argparse.Namespace, inner: Any, recording: Any):
    """The slot's rollout dataset, features as lerobot's record() builds them."""
    from lerobot.configs.video import RGBEncoderConfig
    from lerobot.datasets import (
        LeRobotDataset,
        aggregate_pipeline_dataset_features,
        create_initial_features,
    )
    from lerobot.processor import make_default_processors
    from lerobot.utils.feature_utils import combine_feature_dicts

    t_proc, _, o_proc = make_default_processors()
    features = combine_feature_dicts(
        aggregate_pipeline_dataset_features(
            pipeline=t_proc,
            initial_features=create_initial_features(action=inner.action_features),
            use_videos=True,
        ),
        aggregate_pipeline_dataset_features(
            pipeline=o_proc,
            initial_features=create_initial_features(observation=inner.observation_features),
            use_videos=True,
        ),
    )
    return LeRobotDataset.create(
        args.repo_id,
        args.fps,
        root=args.dataset_root,
        robot_type=inner.name,
        features=features,
        use_videos=True,
        image_writer_threads=4 * len(inner.cameras),  # lerobot default 4 threads per camera
        rgb_encoder=RGBEncoderConfig(**recording.rgb_encoder.model_dump()),
        streaming_encoding=recording.streaming_encoding,
    )


def _slot(robot: Any, feed: PolicyFeed, dataset: Any, args: argparse.Namespace, loop_hz: int):
    """The clocked loop: the slot's ticks, then the PARK move of a normal session end."""
    from lerobot.utils.constants import ACTION, OBS_STR
    from lerobot.utils.feature_utils import build_dataset_frame

    def run(stop) -> None:
        pacer = Pacer(NS_PER_S // loop_hz)
        for _ in range(round(args.episode_time_s * args.fps)):
            if stop.is_set() or robot.state not in STREAMING:
                break
            step = feed.step(robot)
            frame = build_dataset_frame(dataset.features, step.observation, prefix=OBS_STR)
            action = build_dataset_frame(dataset.features, robot.last_applied, prefix=ACTION)
            dataset.add_frame({**frame, **action, "task": args.task})
            pacer.wait()
        if robot.state in STREAMING:  # Table 8b class B: normal session end -> PARK
            k, folder = robot.rollout_index, Path(args.session_dir) / "sidecar"
            robot.inner.close_sidecar()
            robot.inner.open_sidecar(folder / f"park_{k:06d}.jsonl", "park", k)
            robot.supervisor.machine.fire(
                Event.CLASS_B_FAULT,
                Owner.SUPERVISOR,
                reason_code="normal session end",
                reaction_class="B",
            )
        while robot.state is State.PARKING and not stop.is_set():
            robot.get_observation()
            robot.hold_tick()  # GuardedRobot streams G5's PARK step, or HOLD on timeout
            pacer.wait()
        if robot.state is State.PARKED:
            robot.hold_tick()  # AT_REST changed the state; now release, without another goal.

    return run


def _finish(robot: Any, policy: PolicyLink | None, dataset: Any) -> None:
    """Stop the policy process; the e-stop unless PARKED; save; disconnect."""
    if policy is not None:
        policy.close()
    if robot.is_connected and robot.state not in TORQUE_OFF:  # None: never armed
        # Outside link.paused(): if nobody presses the e-stop, the beat stops hold.max_s after the
        # last tick (Table 8b HOLD bound) and the D-08 relay opens HB_TIMEOUT_MS later. stdout is
        # the hidden slot log of eval_cli run, so the prompt goes to the terminal itself.
        with (
            open("/dev/tty", "a", encoding="utf-8") as out,
            open("/dev/tty", encoding="utf-8") as tty,
        ):
            while robot.link.monitor_closed is not False and robot.link.armed:
                out.write(
                    "Followers are holding. Supervising human: press the e-stop now "
                    "(E_STOP_ACTIVE; Table 8b class D onto the padded table); hands stay out of "
                    "both envelopes (S4). Then press Enter: "
                )
                out.flush()
                tty.readline()
        robot.check_estop()  # the monitoring contact logs the cut (Table 8b CUT)
    with robot.link.paused():  # saving and finalizing the dataset are a deliberate wait
        if dataset.has_pending_frames():
            dataset.save_episode()
        dataset.finalize()
    if robot.is_connected:
        robot.disconnect()  # closes the MCU link; reports, not raises, after the e-stop
    else:
        robot.link.close()
