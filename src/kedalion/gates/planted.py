"""Synthetic Gate 1 sidecars: one clean control and the planted defects that MUST fail.

Every number in this module is synthetic test data, placed well inside or well
outside the Table 6 limits. None of them is a lab threshold, a measurement or a
hardware fact.
"""

from __future__ import annotations

import hashlib

from kedalion.gates.episode_qa import (
    BusRead,
    CameraTick,
    EpisodeMeta,
    PhotometricLock,
    SidecarTick,
)
from kedalion.gates.qa_metrics import WRAP_PERIOD_DEG

FPS = 30
CAMERA = "top"
BUS = "follower"
TASK = "clean-control"
JOINTS = (
    "shoulder_pan",
    "shoulder_lift",
    "elbow_flex",
    "wrist_flex",
    "wrist_roll",
    "gripper",
)
_T0 = 100.0
_IDLE, _MOVE, _HOLD = 3, 60, 36
_START = {
    "shoulder_pan": 0.0,
    "shoulder_lift": -20.0,
    "elbow_flex": 30.0,
    "wrist_flex": 10.0,
    "wrist_roll": 170.0,
    "gripper": 10.0,
}
_TRAVEL = {
    "shoulder_pan": 30.0,
    "shoulder_lift": 25.0,
    "elbow_flex": -40.0,
    "wrist_flex": 15.0,
    "wrist_roll": 20.0,
    "gripper": 40.0,
}
_CAMERA_LEAD_S = 0.012


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _wrap(angle_deg: float) -> float:
    half = WRAP_PERIOD_DEG / 2
    return (angle_deg + half) % WRAP_PERIOD_DEG - half


def _pose(i: int) -> dict[str, float]:
    s = min(max((i - _IDLE) / _MOVE, 0.0), 1.0)
    blend = s * s * (3.0 - 2.0 * s)
    pose = {joint: _START[joint] + _TRAVEL[joint] * blend for joint in JOINTS}
    pose["wrist_roll"] = _wrap(pose["wrist_roll"])  # crosses the encoder seam at +180 deg
    return pose


def _frame(k: int) -> tuple[float, str]:
    return _T0 + k / FPS - _CAMERA_LEAD_S, _digest(f"{CAMERA}:{k}")[:16]


def clean_episode() -> tuple[list[SidecarTick], EpisodeMeta]:
    """3.3 s single-arm episode: still start, smooth move with a wrist_roll seam
    crossing, 1.4 s hold; one 30 fps camera delivering one frame per tick; no clamps,
    faults or drops."""
    n = _IDLE + _MOVE + _HOLD
    ticks = []
    for i in range(n):
        t = _T0 + i / FPS + 0.001 * ((7 * i) % 5)
        t_frame, frame_hash = _frame(i)
        target = _pose(min(i + 1, n - 1))
        ticks.append(
            SidecarTick(
                frame_index=i,
                t_loop_start_s=t,
                slot_overrun=False,
                buses={
                    BUS: BusRead(
                        t_read_start_s=t + 0.0003,
                        t_read_end_s=t + 0.0013,
                        retry_count=0,
                        read_failed=False,
                        status={joint: 0 for joint in JOINTS} if i % FPS == 0 else None,
                    )
                },
                cameras={
                    CAMERA: CameraTick(
                        t_frame_s=t_frame,
                        seq=i,
                        frame_hash=frame_hash,
                        arrivals_s=[t_frame],
                    )
                },
                q_follower_deg=_pose(i),
                a_raw=target,
                a_clamped=target,
                clamped=False,
                cage_flag=False,
                watchdog_flag=False,
            )
        )
    lock = {
        "auto_exposure_mode": 1,
        "exposure_time_abs": 50,
        "gain": 0,
        "wb_temperature": 4600,
    }
    meta = EpisodeMeta(
        episode_index=0,
        session_id="session-0001",
        task=TASK,
        fps=FPS,
        cameras={CAMERA: FPS},
        t_start_s=_T0 - 0.01,
        t_end_s=ticks[-1].t_loop_start_s + 1 / FPS,
        temperature_start_c={joint: 35.0 for joint in JOINTS},
        temperature_end_c={joint: 41.0 for joint in JOINTS},
        temperature_rise_60s_c={joint: -0.2 for joint in JOINTS},
        calibration_sha256={
            BUS: _digest("follower-cal"),
            "leader": _digest("leader-cal"),
        },
        dataset_calibration_sha256={
            BUS: _digest("follower-cal"),
            "leader": _digest("leader-cal"),
        },
        photometric_locks={
            CAMERA: PhotometricLock(
                written=lock,
                readback=dict(lock),
                illuminance_step_ratio=2.0,
                image_step_ratio=1.96,
            )
        },
        encoder_dropped_frames={CAMERA: 0},
    )
    return ticks, meta
