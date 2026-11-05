"""SO-101 MuJoCo model loading, two-arm composition and the LeRobot-to-model joint map.

Sim-only (appendix Table 9). The vendored XML is never edited: the 1/300 s timestep and the
table plane are set in memory on the MjSpec before compiling.
"""

from __future__ import annotations

import hashlib
import warnings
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
