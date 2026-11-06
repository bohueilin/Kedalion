"""SO-101 MuJoCo model loading, two-arm composition and the LeRobot-to-model joint map.

Sim-only (appendix Table 9). The vendored XML is never edited: the 1/300 s timestep and the
table plane are set in memory on the MjSpec before compiling.
"""

from __future__ import annotations

import hashlib
import math
import warnings
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Annotated, Any, Literal

import mujoco
import numpy as np
import yaml
from pydantic import BaseModel, BeforeValidator, ConfigDict

TIMESTEP_S = 1.0 / 300.0  # Table 9 "Pins": 1/300 s = 10 substeps at 30 Hz
# LeRobot motor names in qpos order = so101.xml joint names (Table 9 "Model of record").
MOTORS = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")
TABLE_GEOM = "table"
TBD = "TBD-measure"
_PLANE_GRID_M = 0.05  # rendering-only grid spacing, copied from Menagerie scene.xml's floor plane


def tbd_to_none(value: object) -> object:
    """Config loaders read the literal "TBD-measure" as "not measured yet" (None)."""
    return None if value == TBD else value


TbdFloat = Annotated[float | None, BeforeValidator(tbd_to_none)]


def load_config_section(path: str | Path, section: str) -> dict[str, Any]:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if raw.get("schema_version") != 1:
        raise ValueError(f"{path}: unsupported schema_version {raw.get('schema_version')!r}")
    return raw[section]


class ModelCompileWarning(RuntimeError):
    """MuJoCo emitted a compiler warning; Table 9 hygiene requires zero."""


def file_sha256(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _compile(spec: mujoco.MjSpec) -> mujoco.MjModel:
    # MjSpec.compile raises compiler warnings as UserWarning; from_xml_path only prints them.
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        model = spec.compile()
    if caught:
        raise ModelCompileWarning("; ".join(str(w.message) for w in caught))
    return model


def _add_table(spec: mujoco.MjSpec) -> None:
    spec.worldbody.add_geom(
        name=TABLE_GEOM, type=mujoco.mjtGeom.mjGEOM_PLANE, size=[0.0, 0.0, _PLANE_GRID_M]
    )


def load_arm(xml_path: str | Path) -> mujoco.MjModel:
    """One arm plus a table plane at z = 0 of its base frame; timestep 1/300 s."""
    spec = mujoco.MjSpec.from_file(str(Path(xml_path).resolve()))
    spec.option.timestep = TIMESTEP_S
    _add_table(spec)
    return _compile(spec)


_ATTACH_OPTION_FIELDS = ("integrator", "cone", "impratio", "iterations", "ls_iterations")


def bimanual_model(
    xml_path: str | Path, base_offset_m: Sequence[float], right_yaw_rad: float = 0.0
) -> mujoco.MjModel:
    """Left arm at the world origin; right arm at base_offset_m, rotated right_yaw_rad about z.

    Names get the prefixes "left_" / "right_". An attach keeps the parent's option values, so
    the child's own solver options are copied into the parent before each attach: this emits no
    attach-conflict warning and keeps so101.xml's options with the 1/300 s timestep.
    """
    offset = [float(v) for v in base_offset_m]
    if len(offset) != 3:
        raise ValueError(f"base_offset_m needs 3 values, got {len(offset)}")
    path = str(Path(xml_path).resolve())
    parent = mujoco.MjSpec()
    _add_table(parent)
    placements = (("left_", [0.0, 0.0, 0.0], 0.0), ("right_", offset, float(right_yaw_rad)))
    for prefix, pos, yaw in placements:
        child = mujoco.MjSpec.from_file(path)  # a fresh child per arm: one spec cannot attach twice
        child.option.timestep = TIMESTEP_S
        for field in _ATTACH_OPTION_FIELDS:
            setattr(parent.option, field, getattr(child.option, field))
        parent.option.timestep = TIMESTEP_S
        quat = [math.cos(yaw / 2.0), 0.0, 0.0, math.sin(yaw / 2.0)]
        frame = parent.worldbody.add_frame(name=f"{prefix}mount", pos=pos, quat=quat)
        parent.attach(child, prefix=prefix, frame=frame)
    return _compile(parent)


GRIPPER_FULL_SCALE = 100.0  # Table 9 "Gripper and units": LeRobot's gripper is linear 0-100


class MappingNotIdentified(ValueError):
    """A joint-map value is still TBD-measure."""


class BodyJointMap(BaseModel):
    """q_model = scale * deg2rad(q_lerobot) + offset_rad (Table 9 "Gripper and units")."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    scale: float
    offset_rad: float


class GripperMap(BaseModel):
    """Affine jaw map: LeRobot 0 -> model_rad_at_0, LeRobot 100 -> model_rad_at_100."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    model_rad_at_0: TbdFloat
    model_rad_at_100: TbdFloat


class UnitMap(BaseModel):
    """Joint map of one physical follower; Table 9 requires it identified per unit."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    status: Literal["identity-assumption", "identified"]
    evidence: str | None = None
    evidence_dir: str | None = None
    shoulder_pan: BodyJointMap
    shoulder_lift: BodyJointMap
    elbow_flex: BodyJointMap
    wrist_flex: BodyJointMap
    wrist_roll: BodyJointMap
    gripper: GripperMap


class JointMapping(BaseModel):
    """Ordered (prefix, unit map) pairs; the order is the model's qpos order."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    arms: tuple[tuple[str, UnitMap], ...]

    @classmethod
    def single(cls, unit: UnitMap) -> JointMapping:
        return cls(arms=(("", unit),))

    @classmethod
    def bimanual(cls, left: UnitMap, right: UnitMap) -> JointMapping:
        return cls(arms=(("left_", left), ("right_", right)))

    def model_joint_names(self) -> list[str]:
        return [f"{prefix}{motor}" for prefix, _ in self.arms for motor in MOTORS]

    def lerobot_keys(self) -> list[str]:
        return [f"{name}.pos" for name in self.model_joint_names()]

    def status(self) -> dict[str, str]:
        return {(prefix.rstrip("_") or "single"): unit.status for prefix, unit in self.arms}


def load_unit_maps(path: str | Path) -> dict[str, UnitMap]:
    units = load_config_section(path, "units")
    return {name: UnitMap.model_validate(unit) for name, unit in units.items()}


def lerobot_to_model(q_deg: Mapping[str, float], mapping: JointMapping) -> np.ndarray:
    """LeRobot `.pos` values (degrees; gripper 0-100) -> model qpos (radians) in qpos order."""
    out: list[float] = []
    for prefix, unit in mapping.arms:
        for motor in MOTORS:
            key = f"{prefix}{motor}.pos"
            if key not in q_deg:
                raise KeyError(f"missing LeRobot key {key!r}")
            value = float(q_deg[key])
            joint_map = getattr(unit, motor)
            if isinstance(joint_map, GripperMap):
                lo, hi = joint_map.model_rad_at_0, joint_map.model_rad_at_100
                if lo is None or hi is None:
                    raise MappingNotIdentified(f"{prefix}gripper map is {TBD}")
                out.append(lo + (hi - lo) * value / GRIPPER_FULL_SCALE)
            else:
                out.append(joint_map.scale * math.radians(value) + joint_map.offset_rad)
    return np.asarray(out, dtype=np.float64)
