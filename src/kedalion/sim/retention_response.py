"""Normalized passive fixture interventions for a vertically guided, double-lug article."""

import math
from xml.etree import ElementTree as ET

import mujoco
import numpy as np

WORLDS = ("open", "keeper", "coindexed_obstacle", "fixed_obstacle", "stiction")
MASSES = (1, 2)
CLEARANCES = (1 / 8, 1 / 4)
STARTS = (0, 45, 90)
TURNS = (-90, 0, 90)
LOADS = (0, 2, 4)
DT = 1 / 200


def _scene(world, mass, clearance):
    xml = ET.Element("mujoco", model="normalized_lug_response")
    ET.SubElement(xml, "option", timestep=str(DT), gravity="0 0 -1", integrator="implicitfast")
    space = ET.SubElement(xml, "worldbody")
    ET.SubElement(
        space, "geom", name="datum", type="plane", size="1 1 0.01", contype="1", conaffinity="0"
    )
    guide = ET.SubElement(space, "body", name="guide", mocap="true")
    ET.SubElement(guide, "site", name="index", size="0.02")
    if world in ("keeper", "coindexed_obstacle", "fixed_obstacle"):
        parent = space if world == "fixed_obstacle" else guide
        for side in (-1, 1):
            ET.SubElement(
                parent,
                "geom",
                name=f"{world}_{side}",
                type="box",
                size=".25 .16666666666666666 .0625",
                pos=f"{side * 0.75} 0 {0.5 + 0.125 + clearance}",
                contype="1",
                conaffinity="0",
            )
    article = ET.SubElement(space, "body", name="article", pos="0 0 .5")
    ET.SubElement(
        article,
        "joint",
        name="travel",
        type="slide",
        axis="0 0 1",
        frictionloss="2" if world == "stiction" else "0",
    )
    ET.SubElement(
        article,
        "geom",
        name="stem",
        type="cylinder",
        size=".25 .5",
        mass=str(mass / 2),
        contype="0",
        conaffinity="1",
    )
    for side in (-1, 1):
        ET.SubElement(
            article,
            "geom",
            name=f"lug_{side}",
            type="box",
            pos=f"{side * 0.75} 0 0",
            size=".2 .1 .0625",
            mass=str(mass / 4),
            contype="0",
            conaffinity="1",
        )
    return ET.tostring(xml, encoding="unicode")


def trial(world, mass, clearance, start, turn, load):
    if (
        world not in WORLDS
        or mass not in MASSES
        or clearance not in CLEARANCES
        or start not in STARTS
        or turn not in TURNS
        or load not in LOADS
    ):
        raise ValueError("unknown normalized fixture condition")
    xml = _scene(world, mass, clearance)
    m = mujoco.MjModel.from_xml_string(xml)
    d = mujoco.MjData(m)
    body = m.body("article").id
    guide = m.body("guide").id
    datum = m.geom("datum").id
    article = set(np.flatnonzero(m.geom_bodyid == body).tolist())
    observed = {
        k: np.empty(800, np.int64 if k in ("time_ticks", "ruler_px") else float)
        for k in ("time_ticks", "angle_rad", "load", "ruler_px", "reaction")
    }
    native = {k: np.zeros(800) for k in ("qpos", "qvel", "qacc", "upper_force", "base_force")}
    native["guide_quat"] = np.empty((800, 4))
    for k in range(800):
        relative = np.clip((k + 1 - 200) / 200, 0.0, 1.0) * turn
        a = math.radians(start + relative)
        d.mocap_quat[0] = [math.cos(a / 2), 0, 0, math.sin(a / 2)]
        d.xfrc_applied[body, 2] = mass * load if k >= 400 else 0
        mujoco.mj_step(m, d)
        q = d.xquat[guide]
        observed["time_ticks"][k] = round(d.time / DT)
        observed["angle_rad"][k] = math.atan2(
            2 * (q[0] * q[3] + q[1] * q[2]), 1 - 2 * (q[2] ** 2 + q[3] ** 2)
        )
        observed["load"][k] = d.xfrc_applied[body, 2]
        observed["ruler_px"][k] = round(16 * d.qpos[0])
        observed["reaction"][k] = d.qfrc_constraint[0]
        for key, v in [("qpos", d.qpos), ("qvel", d.qvel), ("qacc", d.qacc)]:
            native[key][k] = v[0]
        native["guide_quat"][k] = q
        for i in range(d.ncon):
            c = d.contact[i]
            g1, g2 = c.geom
            if (g1 in article) == (g2 in article):
                raise ValueError("unexpected contact outside the observed article")
            target = g1 if g2 in article else g2
            wrench = np.empty(6)
            mujoco.mj_contactForce(m, d, i, wrench)
            direction = 1 if g2 in article else -1
            f = direction * (c.frame.reshape(3, 3).T @ wrench[:3])[2]
            native["base_force" if target == datum else "upper_force"][k] += f
    if any(w.number for w in d.warning) or not all(
        np.isfinite(v).all() for v in (*native.values(), *observed.values())
    ):
        raise ValueError("incomplete native intervention")
    return {"observed": observed, "native": native, "contact_mechanism": world, "scene_xml": xml}
