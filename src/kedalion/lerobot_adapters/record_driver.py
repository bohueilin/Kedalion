"""Supervised teleop recording with the sidecar and Gate 1 at record time; optional SHADOW policy.

`uv run --with macuvc==0.1.0 python -m kedalion.lerobot_adapters.record_driver record|shadow
 --session-dir S --session-id ID --supervising-human NAME --repo-id R --dataset-root D --task T
 --episodes N [--episode-time-s E --reset-time-s Z] [--policy-path P --train-repo-id R0
 --train-root D0]` from Terminal.app (macuvc needs the camera permission of the launching app).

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
saving) restart the deadline and run inside McuLink.paused(). The closing e-stop prompt does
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
  least 60 s old exists (one reading per telemetry period, SidecarRobot.read_telemetry);
- encoder: lerobot keeps a dropped-frame counter only in its StreamingVideoEncoder
  (datasets/video_utils.py:925, 1006-1009), which the frozen `streaming_encoding: false` does
  not build (datasets/lerobot_dataset.py:774-775); after save_episode the driver decodes the
  episode's segment of every video (kedalion.lerobot_adapters.encoder_check) and any difference
  from the recorded frame count is G4's encoder.drops.
A missing record still gives G4's INVALID_EVIDENCE finding (photometric.missing, encoder.missing,
thermal.keys).
"""

from __future__ import annotations

import time
from collections.abc import Mapping
from pathlib import Path

from kedalion.bringup.gate1_records import (
    baseline_wait_s,
    grey_level,
)
from kedalion.bringup.gate1_sidecar import BASELINE_S, NS_PER_S, TEMPERATURE, gate1_episode


def _gate1(root: Path):
    from kedalion.gates.episode_qa import EpisodeQAConfig

    qa_path = root / "configs/gates/episode_qa.yaml"
    return qa_path, EpisodeQAConfig.from_yaml(qa_path)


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


def _thermal_baseline(sidecar, period_s: float) -> None:
    """Table 6 thermal: a Present_Temperature reading at least 60 s before the first frame; the
    followers hold their last goal while the driver waits. Refuse a rising or incomplete
    baseline before any episode starts (design F14, appendix Table 6 thermal)."""
    current = sidecar.read_telemetry()
    wait = baseline_wait_s(sidecar.telemetry_log, time.perf_counter_ns())
    if wait > 0:
        print(f"thermal baseline: holding {wait:.0f} s before the episode (Table 6)")
    while wait > 0:
        time.sleep(min(period_s, wait))
        current = sidecar.read_telemetry()
        wait = baseline_wait_s(sidecar.telemetry_log, time.perf_counter_ns())
    now = time.perf_counter_ns()
    before = [
        values[TEMPERATURE]
        for stamp, values in sidecar.telemetry_log
        if stamp <= now - BASELINE_S * NS_PER_S and isinstance(values.get(TEMPERATURE), Mapping)
    ]
    temperatures = current.get(TEMPERATURE)
    if not before or not isinstance(temperatures, Mapping) or not temperatures:
        raise ValueError("thermal baseline missing (Table 6)")
    baseline = before[-1]
    if set(temperatures) != set(baseline):
        raise ValueError("thermal baseline covers different motors (Table 6)")
    if any(temperatures[motor] > baseline[motor] for motor in temperatures):
        raise ValueError("thermal baseline is rising (Table 6)")


def _policy_predictor(policy_path: str, train_repo_id: str, train_root: str, task: str):
    """SHADOW chunk predictor (lerobot control_utils.py:43-91, act/modeling_act.py:126)."""
    import torch
    from lerobot.datasets import LeRobotDatasetMetadata
    from lerobot.policies import prepare_observation_for_inference
    from lerobot.policies.act import ACTPolicy
    from lerobot.policies.factory import make_pre_post_processors
    from lerobot.utils.constants import OBS_STR
    from lerobot.utils.feature_utils import build_dataset_frame

    device = torch.device("mps")
    policy = ACTPolicy.from_pretrained(policy_path).to(device)
    pre, post = make_pre_post_processors(policy.config, pretrained_path=policy_path)
    meta = LeRobotDatasetMetadata(train_repo_id, root=train_root)
    names = meta.features["action"]["names"]

    def predict(obs: dict) -> list[dict[str, float]]:
        frame = build_dataset_frame(meta.features, obs, prefix=OBS_STR)
        with torch.inference_mode():
            batch = pre(prepare_observation_for_inference(frame, device, task, meta.robot_type))
            chunk = post(policy.predict_action_chunk(batch))
        torch.mps.synchronize()
        rows = chunk.squeeze(0).cpu().numpy()
        return [dict(zip(names, map(float, row), strict=True)) for row in rows]

    return predict
