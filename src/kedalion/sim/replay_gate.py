"""Deterministic replay gate over a recorded joint series (appendix Table 9, Deliverable 1).

mj_forward only, no stochastic component, seeds not applicable; every report is sim-only.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

import mujoco
import numpy as np
from pydantic import BaseModel, ConfigDict, model_validator

from kedalion.sim.cage import CageChecker
from kedalion.sim.model import (
    GRIPPER_FULL_SCALE,
    MOTORS,
    JointMapping,
    TbdFloat,
    lerobot_to_model,
    load_config_section,
)

# Table 1.11 "0.088 deg (360 deg/4095)"; LeRobot's DEGREES normalization divides by 4095.
TICKS_PER_TURN = 4095


def limits_from_calibration(
    calibration: Mapping[str, Mapping[str, int]], prefix: str = ""
) -> dict[str, tuple[float, float]]:
    """LeRobot calibration JSON -> per-key range in LeRobot units.

    Body joints: DEGREES = (raw - mid) * 360 / 4095, mid = (range_min + range_max) / 2
    (lerobot v0.6.1 motors_bus.py, _normalize). Gripper: linear 0-100 (Table 9).
    """
    limits: dict[str, tuple[float, float]] = {}
    for motor in MOTORS:
        lo, hi = int(calibration[motor]["range_min"]), int(calibration[motor]["range_max"])
        if hi <= lo:
            raise ValueError(f"{prefix}{motor}: range_max {hi} <= range_min {lo}")
        if motor == "gripper":
            limits[f"{prefix}{motor}.pos"] = (0.0, GRIPPER_FULL_SCALE)
        else:
            half = (hi - lo) / 2.0 * 360.0 / TICKS_PER_TURN
            limits[f"{prefix}{motor}.pos"] = (-half, half)
    return limits


class ReplaySettings(BaseModel):
    """The `replay:` section of configs/sim/cage.yaml."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    rated_torque_nm: float
    torque_joints: tuple[str, ...]
    grasp_site: str
    payload_kg: TbdFloat

    @classmethod
    def from_yaml(cls, path: str | Path) -> ReplaySettings:
        return cls.model_validate(load_config_section(path, "replay"))


class ReplayLimits(BaseModel):
    """Everything a frame is compared against, apart from the cage thresholds."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    joint_mapping: JointMapping
    calib_range: dict[str, tuple[float, float]]
    rated_torque_nm: float
    torque_joints: tuple[str, ...]
    grasp_site: str
    payload_kg: float

    @model_validator(mode="after")
    def _keys_match(self) -> ReplayLimits:
        expected = set(self.joint_mapping.lerobot_keys())
        if set(self.calib_range) != expected:
            raise ValueError(f"calib_range keys {sorted(self.calib_range)} != {sorted(expected)}")
        return self


class ReplayReport(BaseModel):
    """k of N frames violating, per reason.

    Reasons: calib_range:<key>, model_range:<joint>, cage:<class>,
    contact:<self|arm_arm|table>, gravity_torque:<joint>. A frame counts once per reason and
    once per family (the part before the colon) in frames_by_family.
    """

    model_config = ConfigDict(frozen=True)
    scope: Literal["SIMULATION_ONLY"] = "SIMULATION_ONLY"
    n_frames: int
    k_violating: int
    first_violation_frame: int | None
    by_reason: dict[str, int]
    frames_by_family: dict[str, int]
    responses: dict[str, int]
    min_distance_m: dict[str, float]
    max_abs_torque_nm: dict[str, float]
    mapping_status: dict[str, str]


def _contact_kind(checker: CageChecker, g1: int, g2: int) -> str:
    if checker.table_id in (g1, g2):
        return "table"
    if checker.geom_arm.get(g1) != checker.geom_arm.get(g2):
        return "arm_arm"
    return "self"


class _EpisodeScan:
    """Per-episode accumulators; frame() returns the violation reasons of one frame."""

    def __init__(self, checker: CageChecker, limits: ReplayLimits) -> None:
        model = checker.model
        self.names = limits.joint_mapping.model_joint_names()
        model_names = [model.joint(i).name for i in range(model.njnt)]
        if model_names != self.names:
            raise ValueError(f"model joints {model_names} != mapping joints {self.names}")
        prefixes = [prefix for prefix, _ in limits.joint_mapping.arms]
        self.checker, self.limits = checker, limits
        self.torque_dofs = {
            f"{p}{j}": int(model.jnt_dofadr[model.joint(f"{p}{j}").id])
            for p in prefixes
            for j in limits.torque_joints
        }
        self.site_ids = [model.site(f"{p}{limits.grasp_site}").id for p in prefixes]
        self.payload_force = limits.payload_kg * -model.opt.gravity  # held at each grasp point
        self.jac = np.zeros((3, model.nv))
        self.responses: Counter[str] = Counter()
        self.min_dist: dict[str, float] = {}
        self.max_torque = dict.fromkeys(self.torque_dofs, 0.0)

    def frame(self, frame: Mapping[str, float]) -> set[str]:
        model, data, limits = self.checker.model, self.checker.data, self.limits
        reasons = {
            f"calib_range:{key}"
            for key, (lo, hi) in limits.calib_range.items()
            if not lo <= float(frame[key]) <= hi
        }
        qpos = lerobot_to_model(frame, limits.joint_mapping)
        for i, name in enumerate(self.names):
            if not model.jnt_range[i][0] <= qpos[i] <= model.jnt_range[i][1]:
                reasons.add(f"model_range:{name}")
        result = self.checker.check(qpos)  # qvel = 0 + mj_forward: qfrc_bias is gravity torque
        self.responses[result.response] += 1
        for cls, dist in result.min_distance_m.items():
            self.min_dist[cls] = min(self.min_dist.get(cls, dist), dist)
        reasons.update(f"cage:{v.split(':', 1)[0]}" for v in result.violations)
        for c in range(data.ncon):
            g1, g2 = int(data.contact.geom1[c]), int(data.contact.geom2[c])
            reasons.add(f"contact:{_contact_kind(self.checker, g1, g2)}")
        torque = data.qfrc_bias.copy()
        for site_id in self.site_ids:
            mujoco.mj_jacSite(model, data, self.jac, None, site_id)
            torque += self.jac.T @ self.payload_force
        for joint, dof in self.torque_dofs.items():
            self.max_torque[joint] = max(self.max_torque[joint], abs(float(torque[dof])))
            if abs(torque[dof]) > limits.rated_torque_nm:
                reasons.add(f"gravity_torque:{joint}")
        return reasons


def replay_episode(
    joints_deg_series: Sequence[Mapping[str, float]], checker: CageChecker, limits: ReplayLimits
) -> ReplayReport:
    scan = _EpisodeScan(checker, limits)
    by_reason: Counter[str] = Counter()
    families: Counter[str] = Counter()
    k_violating = 0
    first: int | None = None
    for index, frame in enumerate(joints_deg_series):
        reasons = scan.frame(frame)
        by_reason.update(reasons)
        families.update({reason.split(":", 1)[0] for reason in reasons})
        if reasons:
            k_violating += 1
            first = index if first is None else first
    return ReplayReport(
        n_frames=len(joints_deg_series),
        k_violating=k_violating,
        first_violation_frame=first,
        by_reason=dict(sorted(by_reason.items())),
        frames_by_family=dict(sorted(families.items())),
        responses=dict(sorted(scan.responses.items())),
        min_distance_m=scan.min_dist,
        max_abs_torque_nm=scan.max_torque,
        mapping_status=limits.joint_mapping.status(),
    )


def summarize(reports: Sequence[ReplayReport]) -> dict[str, int]:
    """Table 9 Deliverable 1: "k of N episodes / M frames violate"."""

    def touches(report: ReplayReport, *families: str) -> bool:
        return any(report.frames_by_family.get(family, 0) for family in families)

    return {
        "n_episodes": len(reports),
        "k_episodes_violating": sum(r.k_violating > 0 for r in reports),
        "n_frames": sum(r.n_frames for r in reports),
        "m_frames_violating": sum(r.k_violating for r in reports),
        "k_episodes_contact_or_range": sum(
            touches(r, "contact", "calib_range", "model_range") for r in reports
        ),
        "frames_below_cage_threshold": sum(r.frames_by_family.get("cage", 0) for r in reports),
        "frames_over_gravity_torque": sum(
            r.frames_by_family.get("gravity_torque", 0) for r in reports
        ),
    }


def claim_sentence(
    summary: Mapping[str, int], provenance: Mapping[str, Any], mapping_status: Mapping[str, str]
) -> str:
    """Table 9 "Claim language" for the replay gate, filled only from measured fields."""
    status = ", ".join(f"{unit}: {state}" for unit, state in mapping_status.items())
    return (
        f"Under kinematic model so101.xml (SHA-256 {provenance['xml_sha256']}, Menagerie "
        f"{provenance['menagerie_commit'][:8]}, MuJoCo {provenance['mujoco_version']}, "
        f"{provenance['platform']}) with per-unit joint mapping ({status}; digest "
        f"{provenance['mapping_digest'][:12]}), {summary['k_episodes_contact_or_range']} of "
        f"{summary['n_episodes']} recorded episodes ({summary['n_frames']} frames) produce "
        f"contacts or exceed joint ranges; {summary['frames_below_cage_threshold']} frames fall "
        f"below an S9 cage threshold; {summary['frames_over_gravity_torque']} frames exceed the "
        "gravity-torque limit. Sim-only."
    )
