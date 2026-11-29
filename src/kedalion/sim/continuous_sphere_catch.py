"""Continuous free-sphere falsification fixture and ideal observation of its rigid mark."""

from copy import deepcopy
from math import sqrt
from pathlib import Path
from xml.etree import ElementTree as ET

import mujoco
import numpy as np

from kedalion.sim import custody_seating_observer as obs
from kedalion.sim.bimanual_custody import _copy_jaw
from kedalion.sim.dock_pixels import HEIGHT, WIDTH, measure_angle
from kedalion.sim.gauge_orientation_survey import set_receiver_rotation
from kedalion.sim.jaw_object_support import BODIES, SIDES, _vec

D = 0.058
SUPPORTS = ("target", "stand", "absent")
SPINS = ("none", "kick")
BODY_MARK = np.array([1, 0, 1]) / sqrt(2)


class CatchPlant:
    def __init__(self, xml, angle, center, rotation, mass):
        path = Path(xml).resolve()
        self.center = np.array(center, dtype=float)
        if self.center.shape != (3,) or not np.isfinite(self.center).all() or mass <= 0:
            raise ValueError("positive sphere mass and finite center required")
        source = ET.parse(path).getroot()
        whole = mujoco.MjModel.from_xml_path(str(path))
        data = mujoco.MjData(whole)
        data.qpos[whole.joint("gripper").qposadr] = angle
        mujoco.mj_kinematics(whole, data)
        scene = ET.Element("mujoco", model="continuous_free_sphere_and_catch")
        for tag in ("compiler", "option", "default", "asset"):
            scene.append(deepcopy(source.find(tag)))
        scene.find("compiler").set("meshdir", str(path.parent / "assets"))
        world = ET.SubElement(scene, "worldbody")
        for role in ("donor", "receiver"):
            for body, side in zip(BODIES, SIDES, strict=True):
                _copy_jaw(
                    world,
                    source.find(f".//body[@name='{body}']"),
                    whole,
                    data,
                    body,
                    side,
                    role,
                    np.eye(3),
                    self.center,
                )
        obj = ET.SubElement(world, "body", name="object")
        ET.SubElement(obj, "freejoint", name="object_joint")
        ET.SubElement(
            obj,
            "geom",
            name="sphere",
            type="sphere",
            size=_vec([D / 2]),
            mass=_vec([mass]),
            contype="0",
            conaffinity="1",
        )
        self.floor_z = self.center[2] - 32 * D
        for support in SUPPORTS[:2]:
            body = ET.SubElement(world, "body", name=support, pos=_vec([0, 0, self.floor_z]))
            ET.SubElement(
                body,
                "geom",
                name=support + "_plane",
                type="plane",
                size="1 1 0.01",
                contype="1",
                conaffinity="0",
            )
        self.model = m = mujoco.MjModel.from_xml_string(ET.tostring(scene, encoding="unicode"))
        self.data = mujoco.MjData(m)
        set_receiver_rotation(self, rotation)
        self.sphere = m.geom("sphere").id
        self.body = m.body("object").id
        self.joint = m.joint("object_joint").id
        self.groups = [
            np.flatnonzero(m.geom_bodyid == m.body(role + "_" + side).id)
            for role in ("donor", "receiver")
            for side in SIDES
        ]
        self.planes = [m.geom(name + "_plane").id for name in SUPPORTS[:2]]
        self.channels = {int(g): i for i, group in enumerate(self.groups) for g in group}
        self.channels.update({g: i + 4 for i, g in enumerate(self.planes)})
        self.friction = m.geom_friction.copy()

    def rollout(self, support, spin, friction, *, neutral=False):
        if (
            support not in SUPPORTS
            or spin not in SPINS
            or friction not in ("native", "zero_setting")
        ):
            raise ValueError("unknown catch experiment condition")
        if neutral and (support != "absent" or spin != "none"):
            raise ValueError("unloaded reference requires no plane or kick")
        m, d = self.model, self.data
        mujoco.mj_resetData(m, d)
        m.geom_friction[:] = self.friction
        if friction == "zero_setting":
            for group in self.groups[2:]:
                m.geom_friction[group] = 0
        m.geom_contype[self.planes] = 0
        d.qpos[:3] = self.center
        n = 200 if neutral else 600
        dt = m.opt.timestep
        rows = {
            "qpos": np.empty((n, 7)),
            "qvel": np.empty((n, 6)),
            "time_ns": np.empty(n, dtype=np.int64),
            "pad_normal": np.zeros((n, 4)),
            "pad_up": np.zeros((n, 2)),
            "interface_N": np.zeros((n, 2)),
            "applied_torque_z_Nm": np.zeros(n),
            "subject": np.full(n, self.joint, dtype=np.int64),
        }
        for k in range(n):
            if k in (0, 50, 100, 200):
                active = ((k < 100), (k == 50 or k == 100 and not neutral))
                for i, group in enumerate(self.groups):
                    m.geom_contype[group] = int(active[i // 2])
                if k == 200 and support in SUPPORTS[:2]:
                    m.geom_contype[self.planes[SUPPORTS.index(support)]] = 1
            torque = (
                m.body_inertia[self.body, 2] * 2 * np.pi / dt
                if k == 400 and spin == "kick"
                else 0.0
            )
            d.xfrc_applied[self.body, 5] = torque
            mujoco.mj_step(m, d)
            rows["applied_torque_z_Nm"][k] = torque
            rows["qpos"][k, :] = d.qpos
            rows["qvel"][k, :] = d.qvel
            rows["time_ns"][k] = round(d.time * 1e9)
            for j in range(d.ncon):
                contact = d.contact[j]
                a, b = contact.geom
                if a != self.sphere and b != self.sphere:
                    raise ValueError("unexpected model contact outside the object")
                channel = self.channels[int(a if b == self.sphere else b)]
                wrench = np.empty(6)
                mujoco.mj_contactForce(m, d, j, wrench)
                if channel < 4:
                    rows["pad_normal"][k, channel] += wrench[0]
                    sign = 1 if b == self.sphere else -1
                    rows["pad_up"][k, channel // 2] += (
                        sign * (contact.frame.reshape(3, 3).T @ wrench[:3])[2]
                    )
                else:
                    rows["interface_N"][k, channel - 4] += wrench[0]
        if any(w.number for w in d.warning) or any(not np.isfinite(v).all() for v in rows.values()):
            raise ValueError("invalid native sphere record")
        return rows


def marker_reading(pos, quat, origin, stabilized):
    """Project the front-facing point, with explicit clipped image and poor-direction results."""
    p, q, origin = np.asarray(pos), np.asarray(quat, np.float64), np.asarray(origin)
    if (
        q.shape != (4,)
        or p.shape != (3,)
        or origin.shape != (3,)
        or not all(np.isfinite(v).all() for v in (p, q, origin))
        or abs(q @ q - 1) > 64 * np.finfo(float).eps
    ):
        raise ValueError("expected finite position, optical origin and unit quaternion")
    direction = np.empty(3)
    mujoco.mju_rotVecQuat(direction, BODY_MARK, q)
    if direction[2] <= 0:
        return {"status": "BACK_FACING"}
    uv = np.array([80.0, 60.0])
    sign = np.array([1.0, -1.0])
    if not stabilized:
        uv += (p[:2] - origin[:2]) * sign * 40 / (D / 2)
    center = np.rint(uv).astype(int)
    tip = np.rint(uv + direction[:2] * 40 * sign).astype(int)
    if any(v[0] < 1 or v[0] >= WIDTH - 1 or v[1] < 1 or v[1] >= HEIGHT - 1 for v in (center, tip)):
        return {"status": "OUT_OF_VIEW"}
    # A visible fixed horizontal reference contributes a +30 pixel calibrated direction.
    ref = center + [30, 0]
    return {"center_uv": center.tolist(), "tip_uv": tip.tolist(), **measure_angle(center, ref, tip)}


def observe(subjects, times, first, angles, height, forces, *, initial_subject):
    if not subjects or len(subjects) != len(times) or set(subjects) != {initial_subject}:
        raise ValueError("all four cues must observe one continuous subject")
    sides = [{"status": "COMPATIBLE" if abs(v) <= 1 else "SEPARATE"} for v in height]
    later = obs.dock_receipt(times, angles, sides, {"interface": "seat", "forces": forces})["raw"][
        2:
    ]
    raw = list(first) + later
    return {"raw": raw, "cumulative": obs.cumulative([(subjects[0], status) for status in raw])}
