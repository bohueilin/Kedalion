"""Delegating robot wrapper that writes one sidecar tick per send_action (appendix Table 6).

It wraps any object with the lerobot Robot surface (get_observation, send_action, connect,
disconnect, features, name, cameras). lerobot's record_loop accepts such a wrapper because it
only calls robot.name, get_observation and send_action (lerobot v0.6.1
scripts/lerobot_record.py:227-358); lerobot's own ThreadSafeRobot (rollout/robot_wrapper.py:25-79)
is the same pattern. This module imports nothing from lerobot.

Times are integer nanoseconds of time.perf_counter_ns(); OpenCVCamera.latest_timestamp is
time.perf_counter() seconds taken after decode (cameras/opencv/camera_opencv.py:113-118,
454-489), i.e. the same clock. After each observation read the wrapper takes the newest frame
and its stamp under the camera's frame_lock, hashes the frame (subsampled every
frame_hash_stride pixels, the Table 6 duplicate rule) and stamps the snapshot
(t_cam_snapshot); it also logs the follower positions (q_follower) and keeps every telemetry
reading in telemetry_log, so kedalion.bringup.gate1_sidecar can build G4's Gate 1 sidecar.
Read retries (Table 6 read_retry_count): FeetechMotorsBus.sync_read retries inside _sync_read
and logs each failed attempt only as a DEBUG record "Failed to sync read ..." on the
lerobot.motors.motors_bus logger (motors/motors_bus.py:55, 1182-1191). retry_counter() attaches
one counting handler to that logger, and the wrapper wraps each follower bus's sync_read so the
records of one tick are counted per arm (the observation read, the Status poll, telemetry).
Not observable at v0.6.1 and therefore absent: the camera reader thread's full arrival log
(only the latest frame is kept).
"""

from __future__ import annotations

import functools
import hashlib
import logging
from typing import Any

_BUS_ERRORS = (ConnectionError, RuntimeError, TimeoutError, OSError)
BUS_LOGGER = "lerobot.motors.motors_bus"  # lerobot motors/motors_bus.py:55 (module logger)
FAILED_READ = "Failed to sync read"  # one DEBUG record per failed attempt, motors_bus.py:1188


class RetryCounter(logging.Handler):
    """Counts lerobot's DEBUG records of failed sync_read attempts."""

    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.failed = 0

    def emit(self, record: logging.LogRecord) -> None:
        if record.getMessage().startswith(FAILED_READ):
            self.failed += 1


@functools.cache
def retry_counter() -> RetryCounter:
    """The process-wide counter on lerobot's motors-bus logger, attached once with DEBUG on."""
    counter = RetryCounter()
    logger = logging.getLogger(BUS_LOGGER)
    logger.addHandler(counter)
    logger.setLevel(logging.DEBUG)
    return counter


def frame_hash(frame: Any, stride: int) -> str:
    """SHA-256 of a frame subsampled every `stride` pixels per axis (Table 6 duplicate rule)."""
    return hashlib.sha256(frame[::stride, ::stride].tobytes()).hexdigest()


def arm_buses(robot: Any) -> dict[str, Any]:
    """Feetech buses of a BiSOFollower (left_arm/right_arm) or SOFollower (bus)."""
    if hasattr(robot, "left_arm") and hasattr(robot, "right_arm"):
        return {"left": robot.left_arm.bus, "right": robot.right_arm.bus}
    return {"arm": robot.bus} if hasattr(robot, "bus") else {}
