import json
from pathlib import Path

import numpy as np
import pytest

from kedalion.bringup.gate1_sidecar import gate1_episode, gate1_ticks
from kedalion.gates.episode_qa import EpisodeQAConfig, PhotometricLock, load_sidecar
from kedalion.gates.verdicts import Gate1Verdict
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot

REPO = Path(__file__).resolve().parents[3]
QA = EpisodeQAConfig.from_yaml(REPO / "configs/gates/episode_qa_v1.yaml")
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
    # Recreate the historical projection from the two-motor, one-register fixture.
    # test_gate1_bus_coverage exercises the cadence-stamped full bimanual writer.
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    for row in rows:
        del row["poll_cadence_ticks"]
    return rows, robot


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


def test_missing_session_records_make_gate1_invalid_not_pass(tmp_path, fake_bimanual, step_clock):
    raw, robot = record(tmp_path, fake_bimanual, step_clock)
    result = gate1_episode(raw, tmp_path / "gate1", QA, **meta_fields(robot))
    assert result.verdict is Gate1Verdict.INVALID_EVIDENCE
    ids = {f.id for f in result.findings}
    assert {"photometric.missing", "encoder.missing", "thermal.keys"} <= ids
    ticks, meta = load_sidecar(tmp_path / "gate1")
    assert len(ticks) == 4 and meta.session_id == "s-1"


def test_complete_session_records_pass_the_structural_checks(tmp_path, fake_bimanual, step_clock):
    raw, robot = record(tmp_path, fake_bimanual, step_clock)
    motors = ["left/shoulder_pan", "left/gripper", "right/shoulder_pan", "right/gripper"]
    baseline = (-61 * 10**9, {"Present_Temperature": dict.fromkeys(motors, 30)})
    lock = PhotometricLock(
        written={"exposure": 100},
        readback={"exposure": 100},
        illuminance_step_ratio=2.0,
        image_step_ratio=2.0,
    )
    fields = meta_fields(
        robot,
        telemetry_log=[baseline, *robot.telemetry_log],
        photometric_locks={"wrist_left": lock},
        encoder_dropped_frames={"wrist_left": 0},
    )
    result = gate1_episode(raw, tmp_path / "gate1", QA, **fields)
    assert result.verdict is not Gate1Verdict.INVALID_EVIDENCE
    assert not [f.id for f in result.findings if str(f.severity) == "CRITICAL"]


def test_a_camera_without_a_frame_is_invalid_evidence(tmp_path, fake_bimanual, step_clock):
    raw, robot = record(tmp_path, fake_bimanual, step_clock, frames=False)
    result = gate1_episode(raw, tmp_path / "gate1", QA, **meta_fields(robot))
    assert result.verdict is Gate1Verdict.INVALID_EVIDENCE
    assert [f.id for f in result.findings] == ["sidecar.convert"]
    with pytest.raises(ValueError, match="no frame"):
        gate1_ticks(raw, 30, ["wrist_left"])


def test_packet_errors_survive_conversion_between_register_polls(
    tmp_path, fake_bimanual, step_clock
):
    raw, _ = record(tmp_path, fake_bimanual, step_clock)
    raw[1]["status_byte"] = None
    raw[1]["packet_error"] = {"left/shoulder_pan": 2, "right/gripper": 0}
    ticks = gate1_ticks(raw, 30, ["wrist_left"])
    assert ticks[1].buses["follower_left"].packet_error == {"shoulder_pan": 2}
    assert ticks[1].buses["follower_right"].packet_error == {"gripper": 0}
