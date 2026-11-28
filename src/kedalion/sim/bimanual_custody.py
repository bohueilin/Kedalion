"""Counterfactual free-object support by two stationary, modeled jaw fixtures."""

from __future__ import annotations

import math
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET

import mujoco
import numpy as np

from kedalion.sim.jaw_object_support import BODIES, SIDES, _vec, _xyz

LAYOUTS = (
    "coincident",
    "vertical_plus",
    "vertical_minus",
    "vertical_halfturn",
    "across_plus",
    "across_minus",
)
BRANCHES = ("both", "donor", "receiver", "neither")
FIXTURES = ("donor", "receiver")


def orientation(layout, tip_axis):
    if layout not in LAYOUTS:
        raise ValueError("unknown two-fixture orientation")
    line = _xyz(tip_axis)
    if np.linalg.norm(line) == 0:
        raise ValueError("need a nonzero tip line")
    if layout == "coincident":
        return np.eye(3)
    axis = np.array([0.0, 0.0, 1.0])
    if layout.startswith("across"):
        axis = np.cross(axis, line)
        if np.linalg.norm(axis) == 0:
            raise ValueError("the tip line is parallel to the vertical reference")
        axis /= np.linalg.norm(axis)
    angle = (
        math.pi
        if layout.endswith("halfturn")
        else math.pi / 2
        if layout.endswith("plus")
        else -math.pi / 2
    )
    cross = np.cross(axis, np.eye(3)).T
    return np.eye(3) + math.sin(angle) * cross + (1 - math.cos(angle)) * (cross @ cross)


def _copy_jaw(world, source, intact, distances, name, side, role, rotation, center):
    body = distances.body(name)
    pos = body.xpos if role == "donor" else center + rotation @ (body.xpos - center)
    quat = body.xquat.copy()
    if role == "receiver":
        mujoco.mju_mat2Quat(quat, (rotation @ body.xmat.reshape(3, 3)).ravel())
    target = ET.SubElement(
        world, "body", name=f"{role}_{side}", mocap="true", pos=_vec(pos), quat=_vec(quat)
    )
    originals = np.flatnonzero(intact.geom_bodyid == intact.body(name).id)
    for element, gid in zip(source.findall("geom"), originals, strict=True):
        if not (intact.geom_contype[gid] or intact.geom_conaffinity[gid]):
            continue
        geom = deepcopy(element)
        if geom.get("name"):
            geom.set("name", role + "_" + geom.get("name"))
        # Each immobile surface interacts only with the dynamic sphere.
        geom.set("contype", "1")
        geom.set("conaffinity", "0")
        target.append(geom)


class CustodyPlant:
    def __init__(self, xml, angle, center, tip_axis, layout, *, diameter, mass):
        xml = Path(xml).resolve()
        if not all(math.isfinite(v) and v > 0 for v in (diameter, mass)):
            raise ValueError("diameter and mass must be positive finite values")
        self.mass = mass
        self.center = _xyz(center).copy()
        self.rotation = orientation(layout, tip_axis)
        intact = mujoco.MjModel.from_xml_path(str(xml))
        d = mujoco.MjData(intact)
        if not intact.joint("gripper").range[0] <= angle <= intact.joint("gripper").range[1]:
            raise ValueError("jaw pose is outside the XML range")
        d.qpos[intact.joint("gripper").qposadr] = angle
        mujoco.mj_kinematics(intact, d)
        original = ET.parse(xml).getroot()
        scene = ET.Element("mujoco", model="paired_fixed_fixture")
        for tag in ("compiler", "option", "default", "asset"):
            scene.append(deepcopy(original.find(tag)))
        scene.find("compiler").set("meshdir", str(xml.parent / "assets"))
        world = ET.SubElement(scene, "worldbody")
        for role in FIXTURES:
            for name, side in zip(BODIES, SIDES, strict=True):
                _copy_jaw(
                    world,
                    original.find(f".//body[@name='{name}']"),
                    intact,
                    d,
                    name,
                    side,
                    role,
                    self.rotation,
                    self.center,
                )
        obj = ET.SubElement(world, "body", name="object")
        ET.SubElement(obj, "freejoint", name="object_joint")
        ET.SubElement(
            obj,
            "geom",
            name="sphere",
            type="sphere",
            size=_vec([diameter / 2]),
            mass=_vec([mass]),
            contype="0",
            conaffinity="1",
        )
        self.model = mujoco.MjModel.from_xml_string(ET.tostring(scene, encoding="unicode"))
        self.data = mujoco.MjData(self.model)
        self.object = self.model.geom("sphere").id
        self.groups = [
            np.flatnonzero(self.model.geom_bodyid == self.model.body(role + "_" + side).id)
            for role in FIXTURES
            for side in SIDES
        ]
        self.jaw = {int(g): i for i, group in enumerate(self.groups) for g in group}
        self.native_friction = self.model.geom_friction.copy()

    def layout_report(self):
        m, d = self.model, self.data
        mujoco.mj_resetData(m, d)
        d.qpos[:3] = self.center
        mujoco.mj_kinematics(m, d)

        def distance(a, b):
            limit = (
                np.linalg.norm(d.geom_xpos[a] - d.geom_xpos[b])
                + m.geom_rbound[a]
                + m.geom_rbound[b]
            )
            return float(mujoco.mj_geomDistance(m, d, a, b, limit, None))

        donor = np.concatenate(self.groups[:2])
        receiver = np.concatenate(self.groups[2:])
        gaps = np.array([[distance(a, b) for b in receiver] for a in donor])
        locations = np.array([[distance(self.object, g) for g in ids] for ids in (donor, receiver)])
        return {
            "inter_fixture_pairs": int(gaps.size),
            "overlap_pairs": int((gaps < 0).sum()),
            "zero_distance_pairs": int((gaps == 0).sum()),
            "min_inter_fixture_distance_m": float(gaps.min()),
            "disjoint_collision_surfaces": bool(np.all(gaps > 0)),
            "signed_distances_m": gaps.tolist(),
            "fixture_geom_names": [[m.geom(i).name for i in ids] for ids in (donor, receiver)],
            "gauge_distances_m": locations.tolist(),
            "max_sphere_distance_change_m": float(abs(locations[0] - locations[1]).max()),
        }

    def _forces(self):
        normal = np.zeros(4)
        world = np.zeros((4, 3))
        count = np.zeros(4, dtype=int)
        for i in range(self.data.ncon):
            contact = self.data.contact[i]
            a, b = contact.geom
            if a != self.object and b != self.object:
                raise ValueError("unexpected contact between immobile fixtures")
            jaw = self.jaw[int(a if b == self.object else b)]
            wrench = np.zeros(6)
            mujoco.mj_contactForce(self.model, self.data, i, wrench)
            count[jaw] += 1
            normal[jaw] += wrench[0]
            world[jaw] += (1 if b == self.object else -1) * (
                contact.frame.reshape(3, 3).T @ wrench[:3]
            )
        return count, normal, world

    def rollout(self, branch, receiver_friction, *, steps):
        if branch not in (*BRANCHES, "receiver_from_start") or receiver_friction not in (
            "native",
            "zero_setting",
        ):
            raise ValueError("unknown branch or receiving surface setting")
        if type(steps) is not int or steps < 4 or steps % 4:
            raise ValueError("need a whole number of native steps in each of four periods")
        m, d = self.model, self.data
        m.geom_friction[:] = self.native_friction
        if receiver_friction == "zero_setting":
            # Preserve the original jaw surface priority.
            for group in self.groups[2:]:
                m.geom_friction[group] = 0
        mujoco.mj_resetData(m, d)
        d.qpos[:3] = self.center
        rows = {}
        for k in range(steps):
            if branch == "receiver_from_start":
                stage = "receiver"
            elif k < steps // 4:
                stage = "donor"
            elif k < steps // 2:
                stage = "both"
            else:
                stage = branch
            active = (stage in ("both", "donor"), stage in ("both", "receiver"))
            if k in (0, steps // 4, steps // 2):
                for i, group in enumerate(self.groups):
                    m.geom_contype[group] = int(active[i // 2])
            mujoco.mj_step(m, d)
            contacts, normal, world = self._forces()
            sample = {
                "time_after": d.time,
                "center_after": d.qpos[:3].copy(),
                "velocity_after": d.qvel[:3].copy(),
                "quaternion_after": d.qpos[3:].copy(),
                "contact_counts": contacts,
                "normal_force": normal,
                "force_world": world,
                "enabled": active,
            }
            for key, value in sample.items():
                rows.setdefault(key, []).append(value)
        arrays = {k: np.asarray(v) for k, v in rows.items()}
        if any(w.number for w in d.warning) or any(
            not np.isfinite(v).all() for v in arrays.values()
        ):
            raise ValueError("native bimanual contact trace incomplete")
        return arrays


def compare_branches(traces, gravity, dt, mass):
    if set(traces) != set(BRANCHES):
        raise ValueError("all four matched branches are required")
    g = _xyz(gravity)
    if np.linalg.norm(g) == 0 or not all(math.isfinite(x) and x > 0 for x in (dt, mass)):
        raise ValueError("need gravity, positive time and mass")
    down = g / np.linalg.norm(g)
    baseline = traces["neither"]
    n = len(baseline["center_after"])
    switch = n // 2
    if n < 4 or n % 4:
        raise ValueError("incomplete native periods")
    reference = baseline["center_after"][switch - 1]
    free_drop = (baseline["center_after"][-1] - reference) @ down
    out = {}
    for branch, p in traces.items():
        if set(p) != set(baseline) or any(
            p[k].shape != baseline[k].shape
            or not np.array_equal(p[k][:switch], baseline[k][:switch])
            for k in p
        ):
            raise ValueError("branches differ in their pre-withdrawal history")
        expected = np.array([branch in ("both", "donor"), branch in ("both", "receiver")])
        if not np.all(p["enabled"][switch:] == expected):
            raise ValueError("contact availability disagrees with named branch")
        world = p["force_world"][switch:].reshape(n - switch, 2, 2, 3).sum(axis=2)
        normal = p["normal_force"][switch:].reshape(n - switch, 2, 2) > 0
        forces = world.sum(axis=0) * dt
        upward = -forces @ down
        motion = p["center_after"][switch:] - reference
        drop = float(motion[-1] @ down)
        out[branch] = {
            "post_switch_steps": n - switch,
            "final_displacement_m": float(np.linalg.norm(motion[-1])),
            "max_displacement_m": float(np.linalg.norm(motion, axis=1).max()),
            "downward_displacement_m": drop,
            "vertical_displacement_avoided_vs_neither_m": float(free_drop - drop),
            "upward_impulse_by_fixture_Ns": upward.tolist(),
            "support_impulse_fraction_of_gravity": (
                upward / (mass * np.linalg.norm(g) * dt * (n - switch))
            ).tolist(),
            "force_on_both_fixtures_ticks": int(normal.any(axis=2).all(axis=1).sum()),
            "opposing_force_ticks_by_fixture": normal.all(axis=2).sum(axis=0).tolist(),
        }
    return out
