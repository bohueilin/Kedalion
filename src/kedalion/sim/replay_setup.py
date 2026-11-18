"""Public setup of G6's replay gate for other groups (sim-only; appendix Table 9 Deliverable 1).

build_replay() builds what `kedalion cage replay` checks a frame against: the model (one arm or
both, at the measured base-to-base transform), the cage checker of configs/sim/cage.yaml, the
per-unit joint mapping and the calibrated joint ranges, and the payload. ReplaySetup.inputs
names every input by SHA-256 (the actual model XML, sim config, joint mapping and calibrations)
and by number (base offset, yaw, payload), so a bundle that uses the check can store what it ran on.
A TBD-measure value the check needs raises ValueError instead of a guess.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import mujoco

from kedalion.sim.cage import CageChecker, CageConfig
from kedalion.sim.engine import engine_record
from kedalion.sim.hygiene import ModelSettings
from kedalion.sim.model import (
    JointMapping,
    bimanual_model,
    file_sha256,
    lerobot_to_model,
    load_arm,
    load_unit_maps,
)
from kedalion.sim.replay_gate import (
    ReplayLimits,
    ReplaySettings,
    limits_from_calibration,
    replay_episode,
)


@dataclass(frozen=True)
class ReplaySetup:
    settings: ModelSettings
    model: Any
    limits: ReplayLimits
    checker: CageChecker
    calibrations: dict[str, Path]
    placement: dict[str, Any]
    inputs: dict[str, Any]

    def violations(self, frame: Mapping[str, float]) -> list[str]:
        """Violation reasons of one frame (joint range, contact, cage, gravity torque)."""
        return list(replay_episode([frame], self.checker, self.limits).by_reason)

    def cage_response(self, frame: Mapping[str, float]) -> str:
        """The S9 cage response (OK / SLOW / HOLD) to one frame of LeRobot `.pos` keys."""
        return self.checker.check(lerobot_to_model(frame, self.limits.joint_mapping)).response


def build_replay(
    arms: str,
    calibrations: Mapping[str, Path],
    *,
    sim_config: str | Path = "configs/sim/cage.yaml",
    mapping: str | Path = "configs/sim/joint_mapping.yaml",
    base_offset_m: Sequence[float] | None = None,
    right_yaw_rad: float | None = None,
    payload_kg: float | None = None,
) -> ReplaySetup:
    """`arms` is "bimanual", "left" or "right"; None takes the value from the sim config."""
    settings = ModelSettings.from_yaml(sim_config)
    replay = ReplaySettings.from_yaml(sim_config)
    units = load_unit_maps(mapping)
    payload = replay.payload_kg if payload_kg is None else payload_kg
    if payload is None:
        raise ValueError("replay.payload_kg is TBD-measure; pass --payload-kg (0 for no object)")
    placement: dict[str, Any] = {"arms": arms}
    if arms == "bimanual":
        offset = settings.right_base_offset_m if base_offset_m is None else base_offset_m
        yaw = settings.right_base_yaw_rad if right_yaw_rad is None else right_yaw_rad
        if offset is None or yaw is None:
            raise ValueError(
                "model.right_base_offset_m / right_base_yaw_rad are TBD-measure; "
                "pass --base-offset-m X Y Z and --right-yaw-rad R"
            )
        model = bimanual_model(settings.xml, offset, yaw)
        joint_mapping = JointMapping.bimanual(units["left"], units["right"])
        prefixes = {"left": "left_", "right": "right_"}
        placement |= {"right_base_offset_m": list(offset), "right_base_yaw_rad": yaw}
    else:
        model = load_arm(settings.xml)
        joint_mapping = JointMapping.single(units[arms])
        prefixes = {arms: ""}
    missing = sorted(set(prefixes) - set(calibrations))
    if missing:
        raise ValueError(f"--calibration UNIT=PATH needed for {missing}")
    calib_range: dict[str, tuple[float, float]] = {}
    for unit, prefix in prefixes.items():
        calibration = json.loads(Path(calibrations[unit]).read_text(encoding="utf-8"))
        calib_range |= limits_from_calibration(calibration, prefix)
    limits = ReplayLimits(
        joint_mapping=joint_mapping,
        calib_range=calib_range,
        rated_torque_nm=replay.rated_torque_nm,
        torque_joints=replay.torque_joints,
        grasp_site=replay.grasp_site,
        payload_kg=payload,
    )
    used = {unit: Path(calibrations[unit]) for unit in prefixes}
    placement |= {"payload_kg": payload}
    inputs = {
        "engine": engine_record(),
        "mujoco_version": mujoco.__version__,
        "menagerie_commit": settings.menagerie_commit,
        "xml_sha256": file_sha256(settings.xml),
        "sim_config_sha256": file_sha256(Path(sim_config)),
        "joint_mapping_sha256": file_sha256(Path(mapping)),
        "calibration_sha256": {unit: file_sha256(path) for unit, path in used.items()},
        **placement,
    }
    checker = CageChecker(model, CageConfig.from_yaml(sim_config))
    return ReplaySetup(settings, model, limits, checker, used, placement, inputs)
