from pathlib import Path

from kedalion.bringup.calibration import (
    arm_ids,
    calibrate_command,
    calibration_file,
    calibration_snapshot,
)
from kedalion.bringup.rig import RigConfig

REPO = Path(__file__).resolve().parents[3]
RIG = RigConfig.from_yaml(REPO / "configs/robots/rig.yaml", allow_tbd=True)


def test_arm_ids_and_paths(tmp_path):
    assert arm_ids(RIG)["leader_right"] == ("teleop", "kd_leader_right")
    assert calibration_file(tmp_path, "robot", "kd_follower_left") == (
        tmp_path / "robots/so_follower/kd_follower_left.json"
    )
    assert calibrate_command("teleop", "/dev/cu.usbmodem41", "kd_leader_right") == [
        "lerobot-calibrate",
        "--teleop.type=so101_leader",
        "--teleop.port=/dev/cu.usbmodem41",
        "--teleop.id=kd_leader_right",
    ]


def test_snapshot_hashes_raw_bytes(tmp_path):
    path = calibration_file(tmp_path, "robot", "kd_follower_left")
    path.parent.mkdir(parents=True)
    path.write_bytes(b"{}")
    snap = calibration_snapshot(tmp_path, RIG)
    assert snap["kd_follower_left"] == (
        "44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a"
    )
    assert snap["kd_leader_left"] is None
