"""Build lerobot 0.6.1 configs for the rig from configs/robots/rig.yaml and bound ports.

Names (facts-lerobot.md 3.1-3.3, 3.6): SOFollowerConfig(port, disable_torque_on_disconnect,
max_relative_target, cameras, use_degrees, ...), BiSOFollowerConfig(left_arm_config,
right_arm_config, cameras, id), SOLeaderConfig(port, use_degrees, id), BiSOLeaderConfig(
left_arm_config, right_arm_config, id), OpenCVCameraConfig(index_or_path, fps, width, height).
fourcc is not passed: on macOS the AVFoundation backend applies no FOURCC (appendix Table 3),
and lerobot would only log a warning and continue with the default format if a requested fourcc
did not stick (cameras/opencv/camera_opencv.py:262-282). On macOS the Week-0 receipt records
fourcc_reported=false when AVFoundation returns zero and cannot check the negotiated format.
D-05 needs a separate observer, such as the active-format media subtype; this is unverified.
max_relative_target stays None:
Kedalion's GuardedRobot clamps against the last applied target (appendix Table 8a S6).
num_read_retries is 1 (appendix Table 5 liveness: "num_read_retries=1 so an absent motor costs
<= ~40 ms"; lerobot's default is 2, config_so_follower.py:53). sync_read reports each failed try
only as a DEBUG record on the lerobot.motors.motors_bus logger (motors/motors_bus.py:1184-1191);
SidecarRobot counts those records per arm and tick into read_retry_count (Table 6 bus integrity),
and the drivers set the serial timeout derived from Week-0 row 15 on each follower bus
(feetech_bus.apply_serial_timeout).
"""

from __future__ import annotations

from collections.abc import Mapping

from kedalion.bringup.rig import RigConfig


def build_configs(rig: RigConfig, ports: Mapping[str, str]):
    from lerobot.cameras.opencv import OpenCVCameraConfig
    from lerobot.robots.bi_so_follower import BiSOFollowerConfig
    from lerobot.robots.so_follower import SOFollowerConfig
    from lerobot.teleoperators.bi_so_leader import BiSOLeaderConfig
    from lerobot.teleoperators.so_leader import SOLeaderConfig

    cameras = {
        c.name: OpenCVCameraConfig(
            index_or_path=c.index_or_path, fps=c.fps, width=c.width, height=c.height
        )
        for c in rig.cameras
    }

    def follower(side: str) -> SOFollowerConfig:
        return SOFollowerConfig(
            port=ports[f"follower_{side}"],
            use_degrees=rig.use_degrees,
            max_relative_target=None,
            disable_torque_on_disconnect=rig.follower_disable_torque_on_disconnect,
            num_read_retries=1,  # appendix Table 5 liveness; counted by SidecarRobot
        )

    robot = BiSOFollowerConfig(
        left_arm_config=follower("left"),
        right_arm_config=follower("right"),
        cameras=cameras,
        id=rig.robot_id,
    )
    teleop = BiSOLeaderConfig(
        left_arm_config=SOLeaderConfig(port=ports["leader_left"], use_degrees=rig.use_degrees),
        right_arm_config=SOLeaderConfig(port=ports["leader_right"], use_degrees=rig.use_degrees),
        id=rig.teleop_id,
    )
    return robot, teleop
