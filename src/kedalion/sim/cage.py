"""Software cage on the pinned MJCF via mj_geomDistance (appendix Table 8a S9).

Graded response, never an exception: HOLD below a class threshold, SLOW inside the slow band.
The checker is a kinematic computation; reports the replay gate writes with it are sim-only.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import mujoco
import numpy as np
from pydantic import BaseModel, ConfigDict

from kedalion.sim.model import TbdFloat, load_config_section

CageClass = Literal["table_link", "table_jaw", "inter_arm", "gripper_gripper"]
Response = Literal["OK", "SLOW", "HOLD"]


class CageConfig(BaseModel):
    """The `cage:` section of configs/sim/cage.yaml."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    table_geom: str
    link_bodies: tuple[str, ...]
    jaw_bodies: tuple[str, ...]
    table_link_hold_m: float
    table_jaw_hold_m: float
    inter_arm_hold_m: float
    gripper_gripper_floor_m: float
    gripper_gripper_demo_margin_m: float
    gripper_gripper_min_observed_m: TbdFloat
    slow_factor: float

    @classmethod
    def from_yaml(cls, path: str | Path) -> CageConfig:
        return cls.model_validate(load_config_section(path, "cage"))

    def hold_m(self, cls: CageClass) -> float:
        if cls == "gripper_gripper":
            if self.gripper_gripper_min_observed_m is None:
                # S9's gripper exception is not measured yet: the inter-arm rule applies
                return self.inter_arm_hold_m
            observed = self.gripper_gripper_min_observed_m - self.gripper_gripper_demo_margin_m
            return max(self.gripper_gripper_floor_m, observed)
        return {
            "table_link": self.table_link_hold_m,
            "table_jaw": self.table_jaw_hold_m,
            "inter_arm": self.inter_arm_hold_m,
        }[cls]

    def slow_m(self, cls: CageClass) -> float:
        """S9 "halve speed at 2x threshold"; a negative threshold keeps a band of width |h|."""
        hold = self.hold_m(cls)
        return hold + (self.slow_factor - 1.0) * abs(hold)


@dataclass(frozen=True)
class CageResult:
    """min_distance_m per class is capped at the widest slow-band edge (the distmax queried)."""

    min_distance_m: dict[str, float]
    violations: list[str]
    response: Response


def _arm_of(body_name: str) -> tuple[str, str]:
    for prefix in ("left_", "right_"):
        if body_name.startswith(prefix):
            return prefix[:-1], body_name[len(prefix) :]
    return "single", body_name


class CageChecker:
    """check(qpos) queries cage distances after computing kinematics at qpos."""

    def __init__(
        self, model: mujoco.MjModel, config: CageConfig, *, prefilter: bool = True
    ) -> None:
        self.model = model
        self.config = config
        self.data = mujoco.MjData(model)
        self.table_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, config.table_geom)
        if self.table_id < 0:
            raise ValueError(f"model has no geom named {config.table_geom!r}")
        self.geom_arm: dict[int, str] = {}
        links: dict[str, list[int]] = {}
        jaws: dict[str, list[int]] = {}
        for g in range(model.ngeom):
            if g == self.table_id or not (model.geom_contype[g] or model.geom_conaffinity[g]):
                continue
            arm, body = _arm_of(model.body(model.geom_bodyid[g]).name)
            self.geom_arm[g] = arm
            if body in config.link_bodies:
                links.setdefault(arm, []).append(g)
            if body in config.jaw_bodies:
                jaws.setdefault(arm, []).append(g)
        pairs: list[tuple[CageClass, int, int]] = []
        for arm in sorted(set(self.geom_arm.values())):
            pairs += [("table_link", g, self.table_id) for g in links.get(arm, [])]
            pairs += [("table_jaw", g, self.table_id) for g in jaws.get(arm, [])]
        left = [g for g, arm in self.geom_arm.items() if arm == "left"]
        right = [g for g, arm in self.geom_arm.items() if arm == "right"]
        jaw_ids = set(jaws.get("left", [])) | set(jaws.get("right", []))
        for a in left:
            for b in right:
                both = a in jaw_ids and b in jaw_ids
                pairs.append(("gripper_gripper" if both else "inter_arm", a, b))
        self._pairs = pairs
        self.classes: tuple[CageClass, ...] = tuple(dict.fromkeys(cls for cls, _, _ in pairs))
        self._hold = {cls: config.hold_m(cls) for cls in self.classes}
        self._slow = {cls: config.slow_m(cls) for cls in self.classes}
        self._distmax = max(self._slow.values())

        self.prefilter = prefilter
        self._geom_a = np.asarray([a for _, a, _ in pairs], dtype=np.intp)
        self._geom_b = np.asarray([b for _, _, b in pairs], dtype=np.intp)

    def _distance_pairs(self):
        if not self.prefilter:
            return self._pairs
        a, b = self._geom_a, self._geom_b
        # Read the current bounds from the model, including any geometry edits.
        radii = self.model.geom_rbound
        plane = int(mujoco.mjtGeom.mjGEOM_PLANE)
        bounded = (
            (radii[a] > 0)
            & (radii[b] > 0)
            & (self.model.geom_type[a] != plane)
            & (self.model.geom_type[b] != plane)
        )
        delta = self.data.geom_xpos[a] - self.data.geom_xpos[b]
        gap = np.linalg.norm(delta, axis=1) - (radii[a] + radii[b])
        # Unqueried pairs contribute distmax, already the initial class minimum.
        keep = ~(bounded & (gap >= self._distmax))
        return (self._pairs[i] for i in np.flatnonzero(keep))

    def geom_label(self, g: int) -> str:
        name = self.model.geom(g).name
        return name or f"{self.model.body(self.model.geom_bodyid[g]).name}#{g}"

    def check(self, qpos: np.ndarray) -> CageResult:
        q = np.asarray(qpos, dtype=np.float64)
        if q.shape != (self.model.nq,):
            raise ValueError(f"qpos shape {q.shape} != ({self.model.nq},)")
        m, d = self.model, self.data
        d.qpos[:] = q
        d.qvel[:] = 0.0
        mujoco.mj_forward(m, d)  # mj_geomDistance reads geom poses: stale without this
        mins = dict.fromkeys(self.classes, self._distmax)
        violations: list[str] = []
        slow = False
        for cls, a, b in self._distance_pairs():
            dist = mujoco.mj_geomDistance(m, d, a, b, self._distmax, None)
            mins[cls] = min(mins[cls], dist)
            if dist < self._hold[cls]:
                violations.append(f"{cls}:{self.geom_label(a)}|{self.geom_label(b)}")
            elif dist < self._slow[cls]:
                slow = True
        response: Response = "HOLD" if violations else ("SLOW" if slow else "OK")
        return CageResult(min_distance_m=mins, violations=sorted(violations), response=response)
