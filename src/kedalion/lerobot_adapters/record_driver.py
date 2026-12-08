"""Supervised teleop recording with the sidecar and Gate 1 at record time; optional SHADOW policy.

`uv run --with macuvc==0.1.0 python -m kedalion.lerobot_adapters.record_driver record|shadow
 --session-dir S --session-id ID --supervising-human NAME --repo-id R --dataset-root D --task T
 --episodes N [--episode-time-s E --reset-time-s Z] [--policy-path P --train-repo-id R0
 --train-root D0] [--cage]` from Terminal.app (macuvc needs the camera permission of the
launching app). --cage is for the Table 8e row 3 commissioning runs only: GuardedRobot screens
every clamped target with G6's cage (kedalion_guarded.build_cage_check, refused while the base
transform is TBD-measure or the joint mapping is not identified, Table 8a S9), a cage HOLD ends
the session, and such runs use their own repo id and are never training data.

Mirrors the parts of lerobot 0.6.1 record() it needs (scripts/lerobot_record.py:361-543):
make_default_processors, aggregate_pipeline_dataset_features + create_initial_features +
combine_feature_dicts, LeRobotDataset.create, teleop.connect() then robot.connect(),
init_keyboard_listener, VideoEncodingManager, record_loop per episode and reset, save_episode /
clear_episode_buffer, finalize. Differences: the robot is GuardedRobot(SidecarRobot(BiSOFollower))
in TELEOP mode, robot.connect(calibrate=False) after the calibration SOP, and the dataset is
never pushed (no push call exists here; HF_HUB_OFFLINE=1 is set as well).

Session bring-up (kedalion.lerobot_adapters.guarded_session): before connect, preflight refuses
without the Week-0 row-15 p99.9 records or with a TBD-measure value in the follower manifests or
the TELEOP and PARK session registers, and the D-08 heartbeat starts; after connect, the derived
serial timeout goes on each follower bus (appendix Table 5), the Table 2 values lerobot's
configure() overwrote are written back with the D-09 TELEOP session registers and every register
is read back into the session directory (Table 8d guard 7, refused on any mismatch), and G5's
machine enters TELEOP_RECORD (SHADOW for shadow) through ARM with the READY guards. GuardedRobot
then reacts through that machine to liveness, the 1 Hz telemetry and Status (Table 8a S8/S14),
the deadline and the e-stop monitoring contact, and feeds the heartbeat every tick; no episode
starts at 55 C or above (S8), and the loop's deliberate pauses (prompts, thermal baseline,
saving) restart the deadline and run inside McuLink.paused(). Session end runs guarded PARK
and releases only in PARKED; SHADOW follows its HOLD bound first. The fallback e-stop prompt does
not: it repeats until the monitoring contact opens or the D-08 relay drops, and if nobody answers
the beat stops after the Table 8b HOLD bound.

Gate 1 runs on G4's sidecar built by kedalion.bringup.gate1_sidecar, with the records of
kedalion.bringup.gate1_records (appendix Table 6):
- photometric lock: before connecting, the operator types the lux meter readings at the grey
  card with the step lamp off and on (taken with the arms parked, S4); after connect() the
  configs/data/photometric.yaml controls are written through macuvc and read back
  (kedalion.hardware.uvc_lock), the grey-card level of every camera is measured with the lamp
  off and on (a fresh frame from OpenCVCamera.async_read, cameras/opencv/camera_opencv.py:540-578),
  and the session record goes to photometric_lock.json in the session directory and in the
  dataset's meta/ (Table 6); every saved episode reads the controls back again for its record;
- thermal: before each episode the driver waits, holding, until a Present_Temperature reading at
  least 60 s old exists and refuses a rising baseline before record or SHADOW starts
  (one reading per telemetry period, SidecarRobot.read_telemetry);
- encoder: lerobot keeps a dropped-frame counter only in its StreamingVideoEncoder
  (datasets/video_utils.py:925, 1006-1009), which the frozen `streaming_encoding: false` does
  not build (datasets/lerobot_dataset.py:774-775); after save_episode the driver decodes the
  episode's segment of every video (kedalion.lerobot_adapters.encoder_check) and any difference
  from the recorded frame count is G4's encoder.drops.
A missing record still gives G4's INVALID_EVIDENCE finding (photometric.missing, encoder.missing,
thermal.keys).
"""

from __future__ import annotations

import argparse
import json
import os
import threading
import time
from collections.abc import Mapping
from contextlib import ExitStack, nullcontext
from dataclasses import asdict
from pathlib import Path

import yaml
from serial.tools import list_ports

from kedalion.bringup.admission import (
    Gate1ConfigSnapshot,
    admit_episode,
    attempt_path,
    finalize_attempt,
    session_counts,
)
from kedalion.bringup.calibration import calibration_snapshot
from kedalion.bringup.config import Block1Config
from kedalion.bringup.gate import require_energize
from kedalion.bringup.gate1_records import (
    PhotometricConfig,
    baseline_wait_s,
    encoder_mismatch,
    grey_level,
    photometric_lock,
)
from kedalion.bringup.gate1_sidecar import BASELINE_S, NS_PER_S, TEMPERATURE, gate1_episode
from kedalion.bringup.limits import caps_for_mode
from kedalion.bringup.policy_link import PolicyLink
from kedalion.bringup.rig import RigConfig, bind_ports, load_port_identities
from kedalion.bringup.rt_clock import clocked
from kedalion.bringup.shadow import shadow_record
from kedalion.bringup.storage import (
    InsufficientCaptureSpace,
    load_recording_config,
    require_capture_space,
)
from kedalion.bringup.supervision import SupervisorConfig
from kedalion.evidence.canonical import canonical_json_bytes, canonical_json_line, sha256_hex
from kedalion.exit_criteria import exit_record_path, load_exit_record
from kedalion.lerobot_adapters.capture_timing import (
    capture_episode,
    declare_user_activity,
    session_clock,
    task_latency_tier_zero,
)
from kedalion.lerobot_adapters.encoder_check import episode_decode_counts
from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
from kedalion.lerobot_adapters.guarded_session import (
    apply_timeouts,
    calibration_matches,
    heartbeat,
    mode_writer,
    preflight,
    ready_guards,
    releaser,
    restore_registers,
    start_supervisor,
)
from kedalion.lerobot_adapters.kedalion_guarded import build_cage_check
from kedalion.lerobot_adapters.provenance import validate_authorization, write_session_provenance
from kedalion.lerobot_adapters.recording_dataset import (
    close_saved_recording,
    create_recording_dataset,
)
from kedalion.lerobot_adapters.rig_lerobot import build_configs
from kedalion.lerobot_adapters.session_end import (
    _park_on_exit,
    cleanup_steps,
    close_partial_followers,
    confirm_shutdown,
)
from kedalion.lerobot_adapters.shadow_tap import ShadowTap
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from kedalion.safety.liveness import LivenessConfig, LivenessMonitor
from kedalion.safety.states import State

DEFAULT_CAPTURE_CADENCE = "stock"
_CADENCES = ("stock", "absolute-time-constraint", "absolute-ordinary")


def _gate1(root: Path) -> Gate1ConfigSnapshot:
    return Gate1ConfigSnapshot.load(root / "configs/gates/episode_qa.yaml")


def _evaluate(episode_dir: Path, fields: dict):
    """admit_episode's evaluate: raw ticks -> G4 sidecar in episode_dir -> Gate 1 verdict."""

    def evaluate(raw_ticks, _meta, cfg):
        return gate1_episode(raw_ticks, episode_dir, cfg, **fields)

    return evaluate


def _present(snapshot: dict) -> dict:
    return {arm: digest for arm, digest in snapshot.items() if digest is not None}


def _grey_levels(cameras, locks) -> dict[str, float]:
    """Grey-card level per camera from a frame captured after the prompt: the second async_read
    waits for a frame newer than the first (cameras/opencv/camera_opencv.py:540-578)."""
    levels = {}
    for name, lock in locks.items():
        cameras[name].async_read()
        levels[name] = grey_level(cameras[name].async_read(), lock.grey_card_roi)
    return levels


def _grey_card_step(cameras, locks) -> dict[str, tuple[float, float]]:
    """Table 6 lock verification: grey-card level with the step lamp off, then on."""
    input("Grey card in view, step lamp OFF (switched from outside the cell); press Enter: ")
    before = _grey_levels(cameras, locks)
    input("Step lamp ON; press Enter: ")
    after = _grey_levels(cameras, locks)
    input("Step lamp OFF again for recording; press Enter: ")
    return {name: (before[name], after[name]) for name in locks}


def _align_leader(robot, teleop, link) -> None:
    """Align every leader target within one TELEOP step before any action is sent."""
    with link.paused():
        observed = robot.get_observation()
        held = robot.last_applied or {k: float(observed[k]) for k in robot.caps}
        while True:
            robot.check_estop()
            if robot.holding:
                raise RuntimeError(f"leader alignment refused: {robot.hold_reason}")
            action = teleop.get_action()
            if set(held) - action.keys():
                raise ValueError("leader alignment lacks action keys")
            distant = [k for k, cap in robot.caps.items() if abs(float(action[k]) - held[k]) > cap]
            if not distant:
                break
            input(
                "Followers hold; align the leader within one TELEOP cap step for "
                + ", ".join(
                    f"{k}: {float(action[k]) - held[k]:+.1f} (cap {robot.caps[k]:.1f})"
                    for k in distant
                )
                + ". Keep outside the follower zone; press Enter: "
            )
    robot.idle()


class _RecordingFrames:
    """LeRobot record_loop's frame sink; the driver owns image-writer shutdown."""

    def __init__(self, dataset):
        self.fps = dataset.fps
        self.features = dataset.features
        self.add_frame = dataset.add_frame


def record_clock_runner(root, cadence, fps):
    if cadence == "stock":
        return None
    if cadence == "absolute-ordinary":

        def ordinary(run):
            with task_latency_tier_zero():
                return run(threading.Event())

        return ordinary
    limits = Block1Config.from_yaml(root / "configs/bringup/block1.yaml").policy_feed

    def require_grant(granted):
        if not granted:
            raise RuntimeError("capture time-constraint policy was refused")

    def constrained(run):
        return clocked(
            run,
            period_s=1 / fps,
            computation_s=limits.computation_s,
            constraint_s=limits.constraint_s,
            switch_interval_s=limits.switch_interval_s,
            on_policy=require_grant,
        )

    return constrained


def _aligned_record_loop(
    record_loop,
    *,
    robot,
    teleop,
    link,
    guarded,
    timing=None,
    cadence="stock",
    sidecar=None,
    clock_runner=None,
    **kwargs,
):
    _align_leader(guarded, teleop, link)
    dataset = kwargs.get("dataset")
    if dataset is not None:
        kwargs["dataset"] = _RecordingFrames(dataset)
    with timing if timing is not None else nullcontext() as finish:
        if cadence == "stock":
            return record_loop(robot=robot, teleop=teleop, **kwargs)
        from kedalion.lerobot_adapters.buffered_recording import buffered_record_loop

        return buffered_record_loop(
            robot=robot,
            teleop=teleop,
            sidecar=sidecar,
            clock_runner=clock_runner,
            on_capture_end=lambda: finish(exit="returned"),
            defer_replay=True,
            **kwargs,
        )


class ThermalBaselineRefusal(ValueError):
    """Table 6 refusal: end the session through PARK before resting and restarting."""


def _thermal_baseline(sidecar, period_s: float) -> None:
    """Table 6 thermal: a Present_Temperature reading at least 60 s before the first frame; the
    followers hold their last goal while the driver waits. Refuse a rising or incomplete
    baseline before any episode starts (design F14, appendix Table 6 thermal)."""
    current = sidecar.read_telemetry()
    first = current.get(TEMPERATURE)
    if not isinstance(first, Mapping) or not first:
        raise ThermalBaselineRefusal("thermal baseline missing (Table 6)")
    wait = baseline_wait_s(sidecar.telemetry_log, time.perf_counter_ns())
    if wait > 0:
        print(f"thermal baseline: holding {wait:.0f} s before the episode (Table 6)")
    while wait > 0:
        time.sleep(min(period_s, wait))
        current = sidecar.read_telemetry()
        temperatures = current.get(TEMPERATURE)
        if not isinstance(temperatures, Mapping) or set(temperatures) != set(first):
            raise ThermalBaselineRefusal("thermal baseline incomplete (Table 6)")
        wait = baseline_wait_s(sidecar.telemetry_log, time.perf_counter_ns())
    now = time.perf_counter_ns()
    before = [
        values[TEMPERATURE]
        for stamp, values in sidecar.telemetry_log
        if stamp <= now - BASELINE_S * NS_PER_S and isinstance(values.get(TEMPERATURE), Mapping)
    ]
    temperatures = current.get(TEMPERATURE)
    if not before or not isinstance(temperatures, Mapping) or not temperatures:
        raise ThermalBaselineRefusal("thermal baseline missing (Table 6)")
    baseline = before[-1]
    if set(temperatures) != set(baseline):
        raise ThermalBaselineRefusal("thermal baseline covers different motors (Table 6)")
    if any(temperatures[motor] > baseline[motor] for motor in temperatures):
        raise ThermalBaselineRefusal("thermal baseline is rising (Table 6)")


def _policy_predictor(policy_path: str, train_repo_id: str, train_root: str, task: str):
    """SHADOW predictor: the ACT policy runs in the policy process (kedalion.bringup.policy_link,
    kedalion.lerobot_adapters.act_policy), started before any servo is energized; the tap's
    worker thread builds the observation frame with the training dataset's features (lerobot
    build_dataset_frame) and waits for the chunk. Returns (predict, link)."""
    from lerobot.datasets import LeRobotDatasetMetadata

    from kedalion.lerobot_adapters.policy_payload import feature_payload

    meta = LeRobotDatasetMetadata(train_repo_id, root=train_root)
    kwargs = {
        "policy_path": policy_path,
        "task": task,
        "robot_type": meta.robot_type,
        "action_names": list(meta.features["action"]["names"]),
        "whole_chunk": True,  # Table 8c: divergence up to h = 30 ticks needs the whole chunk_size
    }
    payload = feature_payload(meta.features)
    link = PolicyLink("kedalion.lerobot_adapters.act_policy:act_chunks", kwargs)
    try:
        link.wait_ready()
    except BaseException as error:
        with cleanup_steps(error) as attempt, attempt():
            link.close()
        raise

    def predict(obs: dict) -> list[dict[str, float]]:
        return link.call(payload(obs)) or []

    predict.payload = payload
    return predict, link


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="record_driver")
    parser.add_argument("mode", choices=["record", "shadow"])
    for flag in (
        "--session-dir",
        "--session-id",
        "--supervising-human",
        "--repo-id",
        "--dataset-root",
        "--task",
    ):
        parser.add_argument(flag, required=True)
    parser.add_argument("--episodes", type=int, required=True)
    parser.add_argument("--episode-time-s", type=float, default=60.0)  # DatasetRecordConfig default
    parser.add_argument("--reset-time-s", type=float, default=60.0)  # DatasetRecordConfig default
    parser.add_argument("--capture-cadence", choices=_CADENCES)
    parser.add_argument("--declare-user-activity", action="store_true")
    parser.add_argument("--policy-path")
    parser.add_argument("--hw-session", type=Path)  # SHADOW: human-issued session authority
    parser.add_argument("--train-repo-id")
    parser.add_argument("--train-root")
    parser.add_argument("--commissioning", action="store_true")  # Table 8a S6 keypoint speed
    parser.add_argument("--cage", action="store_true")  # Table 8e row 3 commissioning only
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    cadence = args.capture_cadence or (
        DEFAULT_CAPTURE_CADENCE if args.mode == "record" else "stock"
    )
    if args.mode == "shadow" and cadence != "stock":
        parser.error("buffered capture is available for dataset recording")
    root, session = Path(args.root), Path(args.session_dir)
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ.pop("HF_TOKEN", None)
    require_energize(
        root, args.supervising_human, session_dir=session, session_id=args.session_id, tier="block1"
    )
    readback_path = exit_record_path(session, "S7-01-register-readback")  # Table 8d guard 7
    readback = load_exit_record(readback_path) if readback_path.is_file() else None
    if readback is None or readback.outcome != "PASS" or readback.run_id != args.session_id:
        # connect(calibrate=False) skips lerobot's is_calibrated check (so_follower.py:98-103)
        raise SystemExit(f"{readback_path}: register read-back not PASS for {args.session_id}")
    try:  # appendix Table 5 timeouts from Week-0 row 15; D-09 values measured (Table 2)
        preflight(root, "TELEOP")
    except (OSError, ValueError) as error:
        raise SystemExit(f"session refused before energizing: {error}") from error
    recording = load_recording_config(root / "configs/data/recording.yaml")
    dataset_destination = Path(args.dataset_root) if args.mode == "record" else None
    try:
        if dataset_destination is not None:
            require_capture_space(dataset_destination, args.episode_time_s, recording.fps)
        require_capture_space(session, args.episode_time_s, recording.fps, video=False)
    except (InsufficientCaptureSpace, OSError, ValueError) as error:
        print(f"no new episode: {error}")
        return 2
    rig = RigConfig.from_yaml(root / "configs/robots/rig.yaml")
    sidecar_cfg = yaml.safe_load((root / "configs/data/sidecar.yaml").read_text(encoding="utf-8"))
    ports = bind_ports(
        load_port_identities(root / "configs/robots/ports.yaml"), list_ports.comports()
    )
    photometric = PhotometricConfig.from_yaml(root / "configs/data/photometric.yaml")
    locks = {camera.name: photometric.lock(camera.name) for camera in rig.cameras}
    written = {name: dict(lock.controls) for name, lock in locks.items()}
    lux = (  # Table 6 lock verification: read at the grey card with the arms parked (S4)
        float(input("Grey card, step lamp OFF: lux meter reading: ")),
        float(input("Grey card, step lamp ON: lux meter reading: ")),
    )
    telemetry_period_s = sidecar_cfg["telemetry_every_ticks"] / recording.fps

    from lerobot.configs.video import RGBEncoderConfig
    from lerobot.datasets import (
        VideoEncodingManager,
        aggregate_pipeline_dataset_features,
        create_initial_features,
    )
    from lerobot.processor import make_default_processors
    from lerobot.robots import make_robot_from_config
    from lerobot.scripts.lerobot_record import record_loop
    from lerobot.teleoperators import make_teleoperator_from_config
    from lerobot.utils.constants import HF_LEROBOT_CALIBRATION  # utils/constants.py:76-77
    from lerobot.utils.feature_utils import combine_feature_dicts
    from lerobot.utils.keyboard_input import init_keyboard_listener
    from lerobot.utils.utils import init_logging

    from kedalion.hardware.uvc_lock import lock_camera, read_camera  # needs macuvc

    # Console at INFO as lerobot's record() starts (scripts/lerobot_record.py:368): importing
    # lerobot already gave the root logger a stderr handler (utils/import_utils.py:65), so the
    # DEBUG retry records retry_counter() enables would otherwise print on the terminal.
    init_logging()

    robot_cfg, teleop_cfg = build_configs(rig, ports)
    inner = make_robot_from_config(robot_cfg)
    teleop = make_teleoperator_from_config(teleop_cfg)
    sidecar = SidecarRobot(
        inner,
        sidecar_cfg["status_every_ticks"],
        sidecar_cfg["telemetry_every_ticks"],
        sidecar_cfg["telemetry_registers"],
        frame_hash_stride=sidecar_cfg["frame_hash_stride"],
    )
    from kedalion.safety.limiter import clamp_step
    from kedalion.sim.commissioning import build_commissioning_limiter

    commissioning = args.commissioning or args.cage
    robot = GuardedRobot(
        sidecar,
        caps_for_mode(root / "configs/safety/limits.yaml", "TELEOP", inner.action_features),
        clamp=build_commissioning_limiter(root) if commissioning else clamp_step,
        cage_check=build_cage_check(root) if args.cage else None,  # Table 8e row 3 jogs (S9)
        liveness=LivenessMonitor(LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml")),
        slot_ns=NS_PER_S // recording.fps,
    )
    tap = policy = None
    authorization = shadow_execution = None
    qa_snapshot = _gate1(root)
    capture_clock = record_clock_runner(root, cadence, recording.fps)
    stamp = time.strftime("%Y%m%dT%H%M%S")
    ledger = session / "gate1_ledger.jsonl"
    cal_root = Path(HF_LEROBOT_CALIBRATION)  # lerobot's resolved path; the variable may be unset
    dataset_calibration = _present(calibration_snapshot(cal_root, rig))  # this session's epoch
    listener = link = supervisor = video = primary_error = None
    dataset = None
    loop_robot = robot
    leader_connect_attempted = follower_connect_attempted = False
    held_attempt = None
    try:
        if args.mode == "shadow":  # the policy process loads its checkpoint before connect
            predict, policy = _policy_predictor(
                args.policy_path, args.train_repo_id, args.train_root, args.task
            )
            if args.hw_session is None:
                raise ValueError("SHADOW requires --hw-session for hardware provenance")
            authorization = json.loads(args.hw_session.read_bytes())
            validate_authorization(
                authorization,
                args.supervising_human,
                policy.info["checkpoint_sha256"],
                task=args.task,
            )
            tap = ShadowTap(robot, predict)
        loop_robot = tap or robot
        t_proc, r_proc, o_proc = make_default_processors()
        if args.mode == "record":
            features = combine_feature_dicts(
                aggregate_pipeline_dataset_features(
                    pipeline=t_proc,
                    initial_features=create_initial_features(action=inner.action_features),
                    use_videos=True,
                ),
                aggregate_pipeline_dataset_features(
                    pipeline=o_proc,
                    initial_features=create_initial_features(
                        observation=inner.observation_features
                    ),
                    use_videos=True,
                ),
            )
            dataset = create_recording_dataset(
                args.repo_id,
                recording.fps,
                root=args.dataset_root,
                robot_type=inner.name,
                features=features,
                use_videos=True,
                image_writer_threads=4 * len(inner.cameras),  # lerobot default 4 threads per camera
                rgb_encoder=RGBEncoderConfig(**recording.rgb_encoder.model_dump()),
                streaming_encoding=recording.streaming_encoding,
            )
        link = heartbeat(root)  # D-08: the MCU timeout starts at the first HB, before energizing
        leader_connect_attempted = True
        teleop.connect()
        follower_connect_attempted = True
        loop_robot.connect(calibrate=False)
        apply_timeouts(root, inner)
        restore_registers(root, inner, "TELEOP", session / "registers" / f"{stamp}.json")
        supervisor_cfg = SupervisorConfig.from_yaml(root / "configs/safety/supervisor.yaml")
        guards = ready_guards(sidecar.read_telemetry(), supervisor_cfg, calibration_matches(root))
        start = State.SHADOW if args.mode == "shadow" else State.TELEOP_RECORD
        log = session / "transitions" / f"{stamp}.jsonl"
        supervisor = start_supervisor(root, log, start, guards, supervisor_cfg)
        robot.supervise(
            supervisor,
            releaser(inner),
            mode_writer(root, inner),
            estop_open=lambda: link.monitor_closed is False,  # Table 8a S1 monitoring contact
            on_tick=link.feed,
        )
        _align_leader(robot, teleop, link)  # session start, before any streaming
        uvc_readback = {
            name: lock_camera(lock.uvc_name, lock.uvc_serial, written[name])
            for name, lock in locks.items()
        }
        with link.paused():
            grey = _grey_card_step(inner.cameras, locks)
        session_locks = {
            name: photometric_lock(written[name], uvc_readback[name], lux, grey[name]).model_dump()
            for name in locks
        }
        lock_file = canonical_json_bytes({"session_id": args.session_id, "locks": session_locks})
        (session / "photometric_lock.json").write_bytes(lock_file + b"\n")
        if authorization is not None:
            packet = write_session_provenance(
                root,
                session,
                args.session_id,
                authorization,
                args.supervising_human,
                policy.info["checkpoint_sha256"],
                task=args.task,
            )
            shadow_execution = {
                "session_id": args.session_id,
                "task": args.task,
                "captured_at_utc": packet["captured_at_utc"],
                "provenance_sha256": sha256_hex(canonical_json_line(packet)),
            }
        if dataset is not None:  # Table 6: meta/photometric_lock.json present in the dataset
            (Path(dataset.root) / "meta/photometric_lock.json").write_bytes(lock_file + b"\n")
        listener, events = init_keyboard_listener()
        session_clock(session, args.session_id)
        # Retain the video context until shutdown is confirmed. Its exit finalizes encoding.
        with ExitStack() as opened:
            if dataset is not None:
                opened.enter_context(VideoEncodingManager(dataset))
                video = opened.pop_all()
            saved, attempt = 0, 1
            while saved < args.episodes and not events["stop_recording"]:
                k = dataset.num_episodes if dataset is not None else saved
                path = attempt_path(session, "episode", k, attempt)
                try:
                    with link.paused():
                        _thermal_baseline(sidecar, telemetry_period_s)
                except ThermalBaselineRefusal as error:
                    print(f"no new episode: {error}; PARK and rest before a new session")
                    break
                refusal = robot.episode_start_refusal(sidecar.read_telemetry())
                if refusal:
                    print(f"no new episode: {refusal}; let the followers cool, then a new session")
                    break
                try:
                    if dataset_destination is not None:
                        require_capture_space(
                            dataset_destination, args.episode_time_s, recording.fps
                        )
                    require_capture_space(session, args.episode_time_s, recording.fps, video=False)
                except (InsufficientCaptureSpace, OSError, ValueError) as error:
                    print(f"no new episode: {error}")
                    break
                if args.declare_user_activity:
                    with link.paused():
                        declare_user_activity()
                sidecar.open_sidecar(path, "record", k)
                robot.idle()  # the pause before this loop was deliberate (saving, baseline)
                captured = _aligned_record_loop(
                    record_loop,
                    link=link,
                    guarded=robot,
                    robot=loop_robot,
                    timing=capture_episode(
                        session,
                        path,
                        k,
                        sidecar,
                        recording.fps,
                        fixed_grid=cadence != "stock",
                        activity_declared=args.declare_user_activity,
                    ),
                    cadence=cadence,
                    sidecar=sidecar,
                    clock_runner=capture_clock,
                    events=events,
                    fps=recording.fps,
                    teleop_action_processor=t_proc,
                    robot_action_processor=r_proc,
                    robot_observation_processor=o_proc,
                    dataset=dataset,
                    teleop=teleop,
                    control_time_s=args.episode_time_s,
                    single_task=args.task,
                )
                sidecar.close_sidecar()
                if robot.holding:
                    print(
                        f"HOLD latched ({robot.hold_reason}); the session ends after this episode"
                    )
                    events["stop_recording"] = True
                if not events["stop_recording"]:
                    sidecar.open_sidecar(attempt_path(session, "reset", k, attempt), "reset", k)
                    robot.idle()
                    _aligned_record_loop(
                        record_loop,
                        link=link,
                        guarded=robot,
                        robot=loop_robot,
                        events=events,
                        fps=recording.fps,
                        teleop_action_processor=t_proc,
                        robot_action_processor=r_proc,
                        robot_observation_processor=o_proc,
                        teleop=teleop,
                        control_time_s=args.reset_time_s,
                        single_task=args.task,
                    )
                    sidecar.close_sidecar()
                if robot.holding:
                    held_attempt = path
                    break  # clearing image buffers can wait on encoder threads
                if events["rerecord_episode"]:
                    events["rerecord_episode"] = events["exit_early"] = False
                    captured = None
                    if dataset is not None:
                        dataset.clear_episode_buffer()
                    finalize_attempt(path, saved=False)
                    attempt += 1
                    continue
                with link.paused():  # saving, decoding and Gate 1 are a deliberate wait
                    if dataset is not None:
                        if captured is not None and cadence != "stock":
                            hashes = session / "capture_hashes"
                            hashes.mkdir(exist_ok=True)
                            report = captured.replay()
                            with (hashes / f"{path.stem}.json").open("xb") as handle:
                                handle.write(canonical_json_line(asdict(report)))
                        if not dataset.has_pending_frames():
                            # A keyboard stop can precede the first frame in record_loop.
                            finalize_attempt(path, saved=False)
                            print(
                                "recording ended without a dataset frame; retained the raw attempt"
                            )
                            break
                        dataset.save_episode()
                        recorded, decoded = episode_decode_counts(dataset)
                    final = finalize_attempt(path, saved=True)
                    if dataset is not None:
                        after = {
                            name: read_camera(lock.uvc_name, lock.uvc_serial, list(written[name]))
                            for name, lock in locks.items()
                        }
                        fields = {
                            "episode_index": k,
                            "session_id": args.session_id,
                            "task": args.task,
                            "fps": recording.fps,
                            "camera_fps": {camera.name: camera.fps for camera in rig.cameras},
                            "calibration_sha256": _present(calibration_snapshot(cal_root, rig)),
                            "dataset_calibration_sha256": dataset_calibration,
                            "telemetry_log": sidecar.telemetry_log,
                            "photometric_locks": {
                                name: photometric_lock(written[name], after[name], lux, grey[name])
                                for name in locks
                            },
                            "encoder_dropped_frames": encoder_mismatch(recorded, decoded),
                            "recorded_frames": recorded,
                        }
                        episode_dir = session / "gate1" / f"episode_{k:06d}"
                        verdict = admit_episode(
                            final,
                            k,
                            None,
                            None,
                            qa_snapshot,
                            ledger,
                            _evaluate(episode_dir, fields),
                            session_id=args.session_id,
                        )
                        print(f"episode {k}: Gate 1 {verdict}")
                saved, attempt = saved + 1, 1
    except BaseException as error:
        primary_error = error
        raise
    finally:
        with cleanup_steps(primary_error) as attempt:
            with attempt():
                shutdown_log = session / "sidecar" / f"shutdown_{stamp}.jsonl"
                with _park_on_exit(robot, sidecar, supervisor, shutdown_log, 1.0 / recording.fps):
                    sidecar.close_sidecar()
            confirmed = False
            with attempt():
                if follower_connect_attempted:
                    confirm_shutdown(robot, link, _cut_prompt)
                confirmed = True
            with attempt():
                if policy is not None:  # release a ShadowTap worker waiting on the policy
                    policy.close()
            if confirmed:
                with attempt(), link.paused() if link is not None else _null():
                    if held_attempt is not None:
                        with attempt():
                            if dataset is not None:
                                dataset.clear_episode_buffer()
                        with attempt():
                            finalize_attempt(held_attempt, saved=False)
                    if video is not None:
                        kind = type(primary_error) if primary_error is not None else None
                        tb = primary_error.__traceback__ if primary_error is not None else None
                        video.__exit__(kind, primary_error, tb)
                    elif dataset is not None:
                        dataset.finalize()  # startup failure before opening the video context
                with attempt():
                    if follower_connect_attempted and loop_robot.is_connected:
                        try:
                            loop_robot.disconnect()
                        except ConnectionError as error:  # followers may no longer answer
                            print(f"disconnect after the e-stop: {error}")
                            close_partial_followers(inner)
                    elif follower_connect_attempted:
                        close_partial_followers(inner)
            elif dataset is not None:
                with attempt():
                    close_saved_recording(dataset)
            with attempt():
                if leader_connect_attempted:
                    if teleop.is_connected:
                        teleop.disconnect()
                    elif not follower_connect_attempted:
                        # BiSOLeader.connect can raise with just one leader port open.
                        for arm in (teleop.left_arm, teleop.right_arm):
                            with attempt():
                                if arm.is_connected:
                                    arm.disconnect()
            with attempt():
                if link is not None and confirmed:
                    link.close()
            with attempt():
                if listener is not None:
                    listener.stop()
    if dataset is not None:
        # LeRobot counts persisted frames. A normal first-episode refusal has no ledger yet.
        print(
            session_counts(ledger) if dataset.num_episodes or ledger.exists() else {"recorded": 0}
        )
    if tap is not None:
        horizons = Block1Config.from_yaml(root / "configs/bringup/block1.yaml").shadow.horizons
        record = shadow_record(
            tap, horizons, policy.info["checkpoint_sha256"], execution=shadow_execution
        )  # checkpoint as loaded; execution binding retained from capture before streaming
        from kedalion.bringup.runtime_features import attach_shadow

        attach_shadow(record, predict.payload, policy.info)
        (session / "shadow.json").write_bytes(canonical_json_bytes(record) + b"\n")
        divergence = record["divergence"].items()
        print({h: {k: v["p99"] for k, v in keys.items()} for h, keys in divergence})
    return 0


def _cut_prompt():
    input(
        "Followers are holding. Supervising human: press the e-stop now "
        "(E_STOP_ACTIVE; Table 8b class D onto the padded table); "
        "hands stay out of both envelopes (S4). Then press Enter to disconnect: "
    )


class _null:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


if __name__ == "__main__":
    raise SystemExit(main())
