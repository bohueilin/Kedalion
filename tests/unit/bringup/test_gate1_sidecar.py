import json
from pathlib import Path

import numpy as np

from kedalion.bringup.gate1_sidecar import gate1_ticks
from kedalion.gates.episode_qa import EpisodeQAConfig
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot

REPO = Path(__file__).resolve().parents[3]
QA = EpisodeQAConfig.from_yaml(REPO / "configs/gates/episode_qa.yaml")
DIGEST = "a" * 64


def record(tmp_path, fake_bimanual, step_clock, ticks=4, frames=True):
    robot = SidecarRobot(fake_bimanual, 1, 1, ["Present_Temperature"], clock=step_clock)
    path = tmp_path / "episode_000000.jsonl"
    robot.open_sidecar(path, "record", 0)
    camera = fake_bimanual.cameras["wrist_left"]
    for k in range(ticks):
        if frames:
            camera.latest_timestamp = step_clock.now / 1e9
            camera.latest_frame = np.full((4, 4, 3), k, dtype=np.uint8)
        robot.get_observation()
        robot.send_action({"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0})
    robot.close_sidecar()
    return [json.loads(line) for line in path.read_text().splitlines()], robot


def meta_fields(robot, **extra):
    fields = {
        "episode_index": 0,
        "session_id": "s-1",
        "task": "towel_fold",
        "fps": 30,
        "camera_fps": {"wrist_left": 30},
        "calibration_sha256": {"kd_follower_left": DIGEST},
        "dataset_calibration_sha256": {"kd_follower_left": DIGEST},
        "telemetry_log": robot.telemetry_log,
    }
    fields.update(extra)
    return fields


def test_raw_ticks_become_g4_sidecar_ticks(tmp_path, fake_bimanual, step_clock):
    raw, _ = record(tmp_path, fake_bimanual, step_clock)
    raw[1]["read_retry_count"]["left"] = 2
    ticks = gate1_ticks(raw, 30, ["wrist_left"])
    assert [t.buses["follower_left"].retry_count for t in ticks] == [0, 2, 0, 0]
    assert [t.frame_index for t in ticks] == [0, 1, 2, 3]
    assert sorted(ticks[0].buses) == ["follower_left", "follower_right"]
    assert ticks[0].buses["follower_left"].status == {"shoulder_pan": 0, "gripper": 0}
    assert [len(t.cameras["wrist_left"].arrivals_s) for t in ticks] == [1, 1, 1, 1]
    assert ticks[0].cameras["wrist_left"].t_frame_s <= ticks[0].t_loop_start_s
    assert set(ticks[0].q_follower_deg) == set(ticks[0].a_raw) == set(ticks[0].a_clamped)
    assert not ticks[0].clamped
