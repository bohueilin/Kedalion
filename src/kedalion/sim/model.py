"""SO-101 MuJoCo model loading, two-arm composition and the LeRobot-to-model joint map.

Sim-only (appendix Table 9). The vendored XML is never edited: the 1/300 s timestep and the
table plane are set in memory on the MjSpec before compiling.
"""

from __future__ import annotations

import hashlib
import math
import warnings
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Any

import mujoco
import yaml
from pydantic import BeforeValidator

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
