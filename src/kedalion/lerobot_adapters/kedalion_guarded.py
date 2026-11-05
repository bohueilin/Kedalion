"""Guarded device of the rollout driver: GuardedRobot(SidecarRobot(BiSOFollower)).

Ports are resolved by USB serial at every start (Table 1.27); the energize preconditions and the
session's e-stop test are checked before the follower is connected (plan rule 4), and
guarded_session.preflight refuses without the Week-0 row-15 records or with a TBD-measure value
in the follower manifests or in the session registers of the mode and of PARK. AUTONOMOUS mode
refuses to start without the cage check of G6 (CageChecker on bimanual_model, targets mapped by
lerobot_to_model; the per-unit joint mapping must be identified, Table 8a S9). The e-stop MCU
link (`link`) gives the enabling input (pedal line "EN,1") and the monitoring contact (open
latches E_STOP_ACTIVE) and sends the D-08 heartbeat, fed by every tick (docs/protocols/
week0-gate.md). Every tick feeds G5's LivenessMonitor (Table 5). connect() then sets the serial
timeouts, writes back the Table 2 values lerobot's configure() overwrote with the mode's D-09
session registers (Acceleration 100 in AUTONOMOUS) and reads every register back (Table 8d
guard 7), and takes G5's machine from IDLE through ARM and ARM_AUTO to AUTONOMOUS_SUPERVISED:
the READY guards are computed here, the ARMED guards eval_cli checked come from its armed-guards
file for this session, and the enabling input and the register read-back are checked here. Any
refused guard stops before the first action. disconnect() after the e-stop reports the servos'
silence instead of raising. follower_ranges() gives the joint range of each follower key from
its calibration file (G6's limits_from_calibration), for the chunk screening of
kedalion.bringup.policy_feed.
"""

from __future__ import annotations

import json
from pathlib import Path

from kedalion.bringup.rig import RigConfig


def build_cage_check(root: Path):
    """S9 cage over G6 (kedalion.sim): ModelSettings (model section; the measured base-to-base
    transform), CageConfig (cage section), load_unit_maps + JointMapping.bimanual
    (configs/sim/joint_mapping.yaml), bimanual_model(xml, offset, yaw), CageChecker(model,
    config).check(qpos).response, lerobot_to_model over LeRobot `<arm>_<motor>.pos` keys.
    Refuses while the base transform is TBD-measure."""
    from kedalion.sim.cage import CageChecker, CageConfig
    from kedalion.sim.hygiene import ModelSettings
    from kedalion.sim.model import JointMapping, bimanual_model, lerobot_to_model, load_unit_maps

    sim_config = root / "configs/sim/cage.yaml"
    settings = ModelSettings.from_yaml(sim_config)
    if settings.right_base_offset_m is None or settings.right_base_yaw_rad is None:
        raise ValueError(f"{sim_config}: model.right_base_offset_m / right_base_yaw_rad are TBD")
    units = load_unit_maps(root / "configs/sim/joint_mapping.yaml")
    mapping = JointMapping.bimanual(units["left"], units["right"])
    if set(mapping.status().values()) != {"identified"}:  # Table 8a S9 precondition (Table 9)
        raise ValueError(f"configs/sim/joint_mapping.yaml: per-unit mapping {mapping.status()}")
    model = bimanual_model(
        root / settings.xml, settings.right_base_offset_m, settings.right_base_yaw_rad
    )
    checker = CageChecker(model, CageConfig.from_yaml(sim_config))

    def check(target: dict[str, float]) -> str:
        return checker.check(lerobot_to_model(target, mapping)).response

    return check


def follower_ranges(root: Path) -> dict[str, tuple[float, float]]:
    """`<arm>_<motor>.pos` -> (low, high) in LeRobot units from both follower calibrations."""
    from lerobot.utils.constants import HF_LEROBOT_CALIBRATION  # utils/constants.py:76-77

    from kedalion.bringup.calibration import calibration_file
    from kedalion.sim.replay_gate import limits_from_calibration

    rig = RigConfig.from_yaml(root / "configs/robots/rig.yaml")
    ranges: dict[str, tuple[float, float]] = {}
    for side in ("left", "right"):
        path = calibration_file(Path(HF_LEROBOT_CALIBRATION), "robot", f"{rig.robot_id}_{side}")
        ranges |= limits_from_calibration(json.loads(path.read_bytes()), prefix=f"{side}_")
    return ranges
