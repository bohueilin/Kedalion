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
the torque-release callback completed in a torque-off state, the supervising human presses the
e-stop before disconnect. The terminal prompt repeats until the monitoring contact reads open or
the D-08 relay has dropped. A slot that ran without the Mach time-constraint policy exits 3
(Table 5). The dataset stays local (HF_HUB_OFFLINE=1). After shutdown, chunks_{k:06d}.jsonl beside
the rollout sidecar records deliveries and per-tick proposal ancestry. The chunk_provenance
reader checks every recorded raw proposal against that sidecar. If publishing the chunk
archive fails after an otherwise successful shutdown, the driver exits 4.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from kedalion.bringup.config import Block1Config
from kedalion.bringup.policy_feed import PolicyFeed
from kedalion.bringup.policy_link import PolicyLink
from kedalion.bringup.rt_clock import NS_PER_S, Pacer, clocked
from kedalion.bringup.storage import (
    InsufficientCaptureSpace,
    load_recording_config,
    require_capture_space,
)
from kedalion.bringup.supervision import STREAMING, TORQUE_OFF
from kedalion.lerobot_adapters.config_kedalion_guarded import KedalionGuardedConfig
from kedalion.lerobot_adapters.kedalion_guarded import KedalionGuarded, follower_ranges
from kedalion.lerobot_adapters.recording_dataset import (
    close_saved_recording,
    create_recording_dataset,
)
from kedalion.lerobot_adapters.session_end import (
    _park_on_exit,
    cleanup_steps,
    close_partial_followers,
    confirm_shutdown,
)

ACT = "kedalion.lerobot_adapters.act_policy:act_chunks"


def _dataset(args: argparse.Namespace, inner: Any, recording: Any):
    """The slot's rollout dataset, features as lerobot's record() builds them."""
    from lerobot.configs.video import RGBEncoderConfig

    from kedalion.lerobot_adapters.policy_payload import dataset_features

    features = dataset_features(inner)
    return create_recording_dataset(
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


def _operator_notice(message):
    try:
        with open("/dev/tty", "a", encoding="utf-8") as out:
            out.write(message + "\n")
            out.flush()
    except OSError:
        print(message)


def _slot(robot: Any, feed: PolicyFeed, dataset: Any, args: argparse.Namespace, loop_hz: int):
    """The clocked loop: the slot's ticks, then the PARK move of a normal session end."""
    from lerobot.utils.constants import ACTION, OBS_STR
    from lerobot.utils.feature_utils import build_dataset_frame

    def run(stop) -> str:
        pacer = Pacer(NS_PER_S // loop_hz)
        k, folder = robot.rollout_index, Path(args.session_dir) / "sidecar"
        with _park_on_exit(
            robot,
            robot.inner,
            robot.supervisor,
            folder / f"park_{k:06d}.jsonl",
            1.0 / loop_hz,
            notice=_operator_notice,
        ):
            for _ in range(round(args.episode_time_s * args.fps)):
                if stop.is_set():
                    return "stop_requested"
                if robot.state not in STREAMING:
                    return "supervisor_stopped"
                step = feed.step(robot)
                frame = build_dataset_frame(dataset.features, step.observation, prefix=OBS_STR)
                action = build_dataset_frame(dataset.features, robot.last_applied, prefix=ACTION)
                dataset.add_frame({**frame, **action, "task": args.task})
                pacer.wait()
            return "duration_elapsed"

    return run


def _cut_prompt() -> None:
    # eval_cli redirects worker stdout into a blinded slot log.
    with open("/dev/tty", "a", encoding="utf-8") as out, open("/dev/tty", encoding="utf-8") as tty:
        out.write(
            "Followers are holding. Supervising human: press the e-stop now "
            "(E_STOP_ACTIVE; Table 8b class D onto the padded table); hands stay out of "
            "both envelopes (S4). Then press Enter: "
        )
        out.flush()
        if tty.readline() == "":
            raise EOFError("operator terminal closed before shutdown confirmation")


def _finish(robot: Any, policy: PolicyLink | None, dataset: Any) -> None:
    """Complete independent cleanup and report its first error with any later failures."""
    with cleanup_steps() as attempt:
        with attempt():
            if policy is not None:
                policy.close()
        with attempt():
            if (
                robot.is_connected
                and robot.state not in TORQUE_OFF
                and not getattr(robot, "session_end_park_attempted", False)
            ):
                supervisor = robot.supervisor
                period = 1.0 / supervisor.liveness.loop_hz if supervisor is not None else 0.0
                path = (
                    Path(robot.config.session_dir)
                    / "sidecar"
                    / (f"shutdown_{robot.rollout_index:06d}.jsonl")
                )
                with _park_on_exit(
                    robot, robot.inner, supervisor, path, period, notice=_operator_notice
                ):
                    pass
        confirmed = False
        with attempt():
            if robot.state is not None or robot.is_connected or robot.connect_attempted:
                confirm_shutdown(robot, robot.link, _cut_prompt)
            confirmed = True
        if not confirmed:
            with attempt():
                robot.inner.close_sidecar()
            if dataset is not None:
                with attempt():
                    close_saved_recording(dataset)
        else:
            if dataset is not None:
                with attempt(), robot.link.paused():
                    with attempt():
                        if dataset.has_pending_frames():
                            dataset.save_episode()
                    with attempt():
                        dataset.finalize()
            with attempt():
                if robot.is_connected:
                    robot.disconnect()  # closes the MCU link
                else:
                    with attempt():
                        robot.inner.close_sidecar()
                    if robot.connect_attempted:
                        with attempt():
                            close_partial_followers(robot.inner.inner)
                    robot.link.close()


def _prepare_episode(robot: Any, telemetry_period_s: float) -> None:
    """Table 6 thermal preflight and current Table 8d authority before policy ticks."""
    from kedalion.lerobot_adapters.record_driver import _thermal_baseline

    refusal = robot.episode_start_refusal(robot.inner.read_telemetry())
    if refusal:
        raise RuntimeError(refusal)
    with robot.link.paused():
        _thermal_baseline(robot.inner, telemetry_period_s)
    refusal = robot.episode_start_refusal(robot.inner.read_telemetry())
    if refusal:
        raise RuntimeError(refusal)
    robot._armed_guards()  # the authorization can expire during the baseline wait
    robot.idle()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="rollout_driver")
    for flag in ("--policy-path", "--checkpoint-sha256", "--repo-id", "--dataset-root", "--task"):
        parser.add_argument(flag, required=True)
    for flag in ("--session-dir", "--session-id", "--supervising-human", "--armed-guards"):
        parser.add_argument(flag, required=True)
    parser.add_argument("--fps", type=int, required=True)
    parser.add_argument("--episode-time-s", type=float, required=True)
    parser.add_argument("--root", default=".")
    parser.add_argument("--observe-clock", action="store_true")
    args = parser.parse_args(argv)
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ.pop("HF_TOKEN", None)
    root = Path(args.root)
    try:
        require_capture_space(Path(args.dataset_root), args.episode_time_s, args.fps)
        require_capture_space(Path(args.session_dir), args.episode_time_s, args.fps, video=False)
    except (InsufficientCaptureSpace, OSError, ValueError) as error:
        print(f"NOT ARMED capture space: {error}")
        return 2
    block1 = Block1Config.from_yaml(root / "configs/bringup/block1.yaml")
    import yaml
    from lerobot.utils.utils import init_logging

    from kedalion.lerobot_adapters.policy_payload import observation_payload

    init_logging()  # console at INFO: the retry counter's DEBUG records stay off the terminal
    config = KedalionGuardedConfig(
        root=args.root,
        mode="AUTONOMOUS",
        session_dir=args.session_dir,
        session_id=args.session_id,
        supervising_human=args.supervising_human,
        armed_guards=args.armed_guards,
        checkpoint_sha256=args.checkpoint_sha256,
    )
    dataset = None
    observation = payload = feed = None
    try:
        custody_armed = Path(args.armed_guards).read_bytes()
    except OSError:
        custody_armed = None
    chunk_sha = None
    archive_failed = False
    slot_error = None
    slot_end = "interrupted"
    n, policy = block1.policy_feed.n_action_steps, None
    robot = KedalionGuarded(config)  # preflight, ports, sidecar, heartbeat; no torque yet
    try:
        inner = robot.inner.inner
        dataset = _dataset(args, inner, load_recording_config(root / "configs/data/recording.yaml"))
        kwargs = {
            "policy_path": args.policy_path,
            "task": args.task,
            "robot_type": inner.name,
            "action_names": list(dataset.features["action"]["names"]),
        }
        with robot.link.paused():  # loading the checkpoint is a deliberate wait (D-08)
            policy = PolicyLink(ACT, kwargs)
            info = policy.wait_ready()
        if info["checkpoint_sha256"] != args.checkpoint_sha256 or info["n_action_steps"] != n:
            print(f"NOT ARMED: the policy process loaded other weights or a chunk other than {n}")
            return 2
        robot.connect()  # energize check, bring-up, ARM_AUTO (KedalionGuarded)
        from kedalion.lerobot_adapters.provenance import write_session_provenance

        armed_bytes = Path(args.armed_guards).read_bytes()
        armed = json.loads(armed_bytes)
        authorization = armed["authorization"]
        write_session_provenance(
            root,
            Path(args.session_dir),
            args.session_id,
            authorization,
            args.supervising_human,
            args.checkpoint_sha256,
        )
        loop_hz = robot.supervisor.liveness.loop_hz
        sidecar = yaml.safe_load((root / "configs/data/sidecar.yaml").read_text())
        _prepare_episode(robot, sidecar["telemetry_every_ticks"] / loop_hz)
        payload = observation_payload(inner)
        feed = PolicyFeed(
            policy,
            robot.supervisor,
            ranges=follower_ranges(root),
            refill_at=int(block1.chunk_inference.budget_factor * n),  # Table 5
            grace_ticks=round(robot.supervisor.cfg.policy_grace_s * loop_hz),
            blend=block1.policy_feed.blend,  # design 3.5 temporal blend (Table 5)
            payload=payload,
        )
        rt = block1.policy_feed
        callback = _slot(robot, feed, dataset, args, loop_hz)
        clock_options = {}
        if args.observe_clock and armed.get("clock_observation_id") is None:
            print("Clock observation unavailable: no observation ID from the launcher")
        elif args.observe_clock:
            from kedalion.bringup.slot_clock import WorkerObservation

            observation = WorkerObservation(Path(args.armed_guards), armed_bytes)
            callback = observation.wrap(callback)
            clock_options["on_policy"] = observation.policy_result
        slot_end, granted = clocked(
            callback,
            period_s=1.0 / loop_hz,
            computation_s=rt.computation_s,
            constraint_s=rt.constraint_s,
            switch_interval_s=rt.switch_interval_s,
            **clock_options,
        )
        if not granted:  # design 3.5 and Table 5: the loop ran on a default thread
            print("NOT CLOCKED: the slot ran without the Mach time-constraint policy (Table 5)")
            return 3
    except BaseException as error:
        slot_error = error
        raise
    finally:
        try:
            _finish(robot, policy, dataset)
        except BaseException as error:
            if slot_error is None:
                raise
            slot_error.add_note(f"Rollout shutdown failure: {type(error).__name__}: {error}")
            for note in getattr(error, "__notes__", ()):
                slot_error.add_note(note)
        finally:
            if feed is not None:
                # The control thread has joined. Preserve partial attempts after shutdown too.
                index = robot.rollout_index
                path = Path(args.session_dir) / "sidecar" / f"chunks_{index:06d}.jsonl"
                try:
                    chunk_sha = feed.write_chunk_log(
                        path,
                        index,
                        slot_end=slot_end or "unreported",
                        planned_ticks=round(args.episode_time_s * args.fps),
                        sidecar_path=path.with_name(f"rollout_{index:06d}.jsonl"),
                    )
                except (OSError, ValueError) as error:
                    archive_failed = True
                    print(
                        json.dumps(
                            {
                                "event": "CHUNK_PROVENANCE_UNAVAILABLE",
                                "episode_index": index,
                                "error": type(error).__name__,
                                "detail": str(error),
                            }
                        )
                    )
            if custody_armed is not None:
                from kedalion.bringup.slot_custody import publish_worker

                try:
                    publish_worker(
                        Path(args.armed_guards),
                        custody_armed,
                        Path(args.session_dir),
                        robot.rollout_index,
                        robot.inner,
                        chunk_sha,
                        robot.supervisor,
                    )
                except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
                    print(f"Execution custody unavailable: {error}")
            if observation is not None:
                observation.persist()
            if payload is not None and info.get("runtime_features") is not None:
                from kedalion.bringup.runtime_features import persist_rollout

                # Archive after shutdown, outside the control loop. A reporting error cannot
                # change the slot result or introduce a motion precondition.
                try:
                    persist_rollout(
                        Path(args.session_dir), robot.rollout_index, args.session_id, payload, info
                    )
                except (OSError, ValueError) as error:
                    print(f"Runtime feature receipt unavailable: {error}")
    return 4 if archive_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
