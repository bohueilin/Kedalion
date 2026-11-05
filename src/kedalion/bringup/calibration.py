"""Calibration SOP helpers (appendix Table 1.25; facts-lerobot.md section 3.5).

LeRobot 0.6.1 stores follower calibration at $HF_LEROBOT_CALIBRATION/robots/so_follower/<id>.json
and leader calibration at $HF_LEROBOT_CALIBRATION/teleoperators/so_leader/<id>.json
(robots/robot.py:49-53, teleoperators/teleoperator.py:47-53); the bimanual wrappers use ids
<id>_left / <id>_right (robots/bi_so_follower/bi_so_follower.py:55-84). Each arm is calibrated
alone with the single-arm types so the files are exactly where the bimanual classes look.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from kedalion.bringup.rig import RigConfig
from kedalion.evidence.canonical import sha256_hex

Kind = Literal["robot", "teleop"]
_SUBDIR = {"robot": "robots/so_follower", "teleop": "teleoperators/so_leader"}
_TYPE = {"robot": "so101_follower", "teleop": "so101_leader"}


def arm_ids(rig: RigConfig) -> dict[str, tuple[Kind, str]]:
    """Bus name -> (lerobot kind, arm id) for the four arms of the rig."""
    return {
        "follower_left": ("robot", f"{rig.robot_id}_left"),
        "follower_right": ("robot", f"{rig.robot_id}_right"),
        "leader_left": ("teleop", f"{rig.teleop_id}_left"),
        "leader_right": ("teleop", f"{rig.teleop_id}_right"),
    }


def calibration_file(calibration_root: Path, kind: Kind, arm_id: str) -> Path:
    return Path(calibration_root) / _SUBDIR[kind] / f"{arm_id}.json"


def calibrate_command(kind: Kind, port: str, arm_id: str) -> list[str]:
    flag = "robot" if kind == "robot" else "teleop"
    return [
        "lerobot-calibrate",
        f"--{flag}.type={_TYPE[kind]}",
        f"--{flag}.port={port}",
        f"--{flag}.id={arm_id}",
    ]


def calibration_snapshot(calibration_root: Path, rig: RigConfig) -> dict[str, str | None]:
    """arm id -> SHA-256 of its calibration JSON bytes (None if the file is missing)."""
    snapshot: dict[str, str | None] = {}
    for kind, arm_id in arm_ids(rig).values():
        path = calibration_file(calibration_root, kind, arm_id)
        snapshot[arm_id] = sha256_hex(path.read_bytes()) if path.is_file() else None
    return snapshot
