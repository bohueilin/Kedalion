"""Passive dynamics of a generated free sphere near the stationary SO-101 jaw surfaces."""

from __future__ import annotations

import math
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET

import mujoco
import numpy as np

SIDES = ("fixed", "moving")
MASKS = {
    "both": (True, True),
    "fixed": (True, False),
    "moving": (False, True),
    "neither": (False, False),
}
BODIES = ("gripper", "moving_jaw_so101_v1")


def _vec(values):
    return " ".join(format(float(n), ".17g") for n in values)


def _xyz(value):
    point = np.asarray(value, dtype=float)
    if point.shape != (3,) or not np.isfinite(point).all():
        raise ValueError("expected three finite world coordinates")
    return point


def _build(xml, angle, diameter, mass):
    root = ET.parse(xml).getroot()
    whole = mujoco.MjModel.from_xml_path(str(xml))
    data = mujoco.MjData(whole)
    joint = whole.joint("gripper")
    if not joint.range[0] <= angle <= joint.range[1]:
        raise ValueError("jaw angle outside the model interval")
    data.qpos[joint.qposadr] = angle
    mujoco.mj_kinematics(whole, data)
    # Copy the original MJCF classes and assets. The original arm determines each world transform.
    scene = ET.Element("mujoco", model="fixed_jaws_free_sphere")
    for tag in ("compiler", "option", "default", "asset"):
        scene.append(deepcopy(root.find(tag)))
    scene.find("compiler").set("meshdir", str(xml.parent / "assets"))
    world = ET.SubElement(scene, "worldbody")
    for side, name in zip(SIDES, BODIES, strict=True):
        source = root.find(f".//body[@name='{name}']")
        target = ET.SubElement(
            world,
            "body",
            name=side,
            mocap="true",
            pos=_vec(data.body(name).xpos),
            quat=_vec(data.body(name).xquat),
        )
        originals = [i for i in range(whole.ngeom) if whole.geom_bodyid[i] == whole.body(name).id]
        for g, idx in zip(source.findall("geom"), originals, strict=True):
            if whole.geom_contype[idx] or whole.geom_conaffinity[idx]:
                target.append(deepcopy(g))
    obj = ET.SubElement(world, "body", name="object")
    ET.SubElement(obj, "freejoint", name="object_joint")
    ET.SubElement(
        obj, "geom", name="sphere", type="sphere", size=_vec([diameter / 2]), mass=_vec([mass])
    )
    return mujoco.MjModel.from_xml_string(ET.tostring(scene, encoding="unicode"))


class JawObjectPlant:
    """Holds the jaws fixed in model world coordinates and integrates only the free object."""

    def __init__(self, xml, *, angle, diameter, mass):
        if not all(math.isfinite(v) and v > 0 for v in (diameter, mass)):
            raise ValueError("diameter and mass must be positive finite study inputs")
        self.model = _build(Path(xml).resolve(), angle, diameter, mass)
        self.mass = mass
        self.data = mujoco.MjData(self.model)
        self.object = self.model.geom("sphere").id
        self.groups = [
            np.flatnonzero(self.model.geom_bodyid == self.model.body(k).id) for k in SIDES
        ]
        self.side_index = {int(g): j for j, group in enumerate(self.groups) for g in group}
        self.native_type = self.model.geom_contype.copy()
        self.native_affinity = self.model.geom_conaffinity.copy()
        self.native_friction = self.model.geom_friction.copy()

    def initial_distances(self, center):
        mujoco.mj_resetData(self.model, self.data)
        self.data.qpos[:3] = _xyz(center)
        mujoco.mj_kinematics(self.model, self.data)
        results = {}
        for side, group in zip(SIDES, self.groups, strict=True):
            entries = []
            for geom in group:
                upper = (
                    np.linalg.norm(self.data.geom_xpos[geom] - center)
                    + self.model.geom_rbound[geom]
                    + self.model.geom_rbound[self.object]
                )
                dist = mujoco.mj_geomDistance(self.model, self.data, self.object, geom, upper, None)
                entries.append({"name": self.model.geom(geom).name, "distance_m": float(dist)})
            results[side] = entries
        return results

    def _enable(self, active):
        for flag, group in zip(active, self.groups, strict=True):
            self.model.geom_contype[group] = self.native_type[group] if flag else 0
            self.model.geom_conaffinity[group] = self.native_affinity[group] if flag else 0

    def _forces(self):
        counts = np.zeros(2, dtype=int)
        loaded = counts.copy()
        force = np.zeros((2, 3))
        normal = np.zeros(2)
        friction_low = np.full(2, np.inf)
        friction_high = np.zeros(2)
        distance = np.full(2, np.inf)
        for index in range(self.data.ncon):
            contact = self.data.contact[index]
            a, b = contact.geom
            if a != self.object and b != self.object:
                continue
            side = self.side_index[int(a if b == self.object else b)]
            wrench = np.zeros(6)
            mujoco.mj_contactForce(self.model, self.data, index, wrench)
            counts[side] += 1
            loaded[side] += int(wrench[0] > 0)
            normal[side] += wrench[0]
            force[side] += (1 if b == self.object else -1) * (
                contact.frame.reshape(3, 3).T @ wrench[:3]
            )
            friction_low[side] = min(friction_low[side], float(contact.friction[0]))
            friction_high[side] = max(friction_high[side], float(contact.friction[0]))
            distance[side] = min(distance[side], contact.dist)
        return {
            "contact_counts": counts,
            "loaded_contact_counts": loaded,
            "force_world": force,
            "normal_force": normal,
            "effective_friction_min": np.where(counts, friction_low, 0.0),
            "effective_friction_max": friction_high,
            "min_contact_distance": np.where(counts, distance, 0.0),
        }

    def rollout(self, center, gravity, mask, *, friction, steps):
        if mask not in (*MASKS, "release_halfway") or friction not in ("native", "zero_setting"):
            raise ValueError("unknown contact intervention or friction setting")
        if type(steps) is not int or steps < 1 or (mask == "release_halfway" and steps % 2):
            raise ValueError("need positive native steps and a whole halfway release interval")
        center, gravity = _xyz(center), _xyz(gravity)
        m, d = self.model, self.data
        m.opt.gravity[:] = gravity
        m.geom_friction[:] = self.native_friction if friction == "native" else 0
        mujoco.mj_resetData(m, d)
        d.qpos[:3] = center
        rows = {}
        for i in range(steps):
            active = (
                MASKS["both" if i < steps // 2 else "neither"]
                if mask == "release_halfway"
                else MASKS[mask]
            )
            if i == 0 or (mask == "release_halfway" and i == steps // 2):
                self._enable(active)
            before = d.qvel[:3].copy()
            mujoco.mj_step(m, d)
            record = {
                "time_after": d.time,
                "center_after": d.qpos[:3].copy(),
                "quaternion_after": d.qpos[3:].copy(),
                "velocity_before": before,
                "velocity_after": d.qvel[:3].copy(),
                "acceleration_before": d.qacc[:3].copy(),
                "enabled": active,
                **self._forces(),
            }
            for name, value in record.items():
                rows.setdefault(name, []).append(value)
        arrays = {name: np.asarray(values) for name, values in rows.items()}
        if any(w.number for w in d.warning) or any(
            not np.isfinite(v).all() for v in arrays.values()
        ):
            raise ValueError("native integration produced a warning or a nonfinite trace")
        return arrays


def summarize_support(trace, center, gravity, *, mass, dt):
    """Report transient geometry, positive normal forces, and free-object displacement."""
    initial, g = _xyz(center), _xyz(gravity)
    if not all(math.isfinite(v) and v > 0 for v in (mass, dt)):
        raise ValueError("need a positive finite mass and timestep")
    counts = np.asarray(trace["contact_counts"])
    loaded = np.asarray(trace["loaded_contact_counts"])
    n = len(counts)
    fields = {
        "contact_counts": (n, 2),
        "loaded_contact_counts": (n, 2),
        "center_after": (n, 3),
        "force_world": (n, 2, 3),
        "normal_force": (n, 2),
        "velocity_before": (n, 3),
        "velocity_after": (n, 3),
    }
    values = {k: np.asarray(trace[k]) for k in fields}
    if n == 0 or any(v.shape != fields[k] or not np.isfinite(v).all() for k, v in values.items()):
        raise ValueError("incomplete or nonfinite support trace")
    if (
        not all(np.issubdtype(v.dtype, np.integer) for v in (counts, loaded))
        or np.any(loaded < 0)
        or np.any(loaded > counts)
    ):
        raise ValueError("force-bearing contacts must be a subset of all reported contacts")
    positions = values["center_after"]
    both = (loaded > 0).all(axis=1)
    hits = np.flatnonzero(both)
    longest = current = 0
    for event in both:
        current = current + 1 if event else 0
        longest = max(longest, current)
    kinetic_impulse = mass * (values["velocity_after"] - values["velocity_before"])
    contact = values["force_world"]
    impulse_error = kinetic_impulse - dt * (mass * g + contact.sum(axis=1))
    motion = positions - initial
    return {
        "steps": n,
        "bilateral_contact_ticks": int((counts > 0).all(axis=1).sum()),
        "bilateral_loaded_ticks": int(both.sum()),
        "first_bilateral_loaded_step": int(hits[0]) + 1 if len(hits) else None,
        "last_bilateral_loaded_step": int(hits[-1]) + 1 if len(hits) else None,
        "longest_bilateral_loaded_ticks": longest,
        "displacement_after_last_bilateral_m": float(
            np.linalg.norm(positions[-1] - positions[hits[-1]])
        )
        if len(hits)
        else None,
        "final_displacement_m": float(np.linalg.norm(motion[-1])),
        "max_displacement_m": float(np.linalg.norm(motion, axis=1).max()),
        "along_gravity_m": float(motion[-1] @ g / np.linalg.norm(g)) if np.any(g) else None,
        "contact_impulse_Ns_by_jaw": (contact.sum(axis=0) * dt).tolist(),
        "normal_impulse_Ns_by_jaw": (values["normal_force"].sum(axis=0) * dt).tolist(),
        "max_impulse_residual_Ns": float(np.linalg.norm(impulse_error, axis=1).max()),
    }
