"""Replay all named single-sphere release, catch and spin controls under the frozen protocol."""

import argparse
import json
from collections import Counter, defaultdict
from functools import partial
from hashlib import sha256
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

import mujoco
import numpy as np

from kedalion.bringup.training_view import _publish
from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_line
from kedalion.sim import continuous_sphere_catch as plant
from kedalion.sim import custody_seating_observer as obs
from kedalion.sim.continuous_sphere_catch import D
from kedalion.sim.gauge_orientation_survey import rotation_matrix
from kedalion.sim.hygiene import ModelSettings
from kedalion.sim.replay_residual_setup import compile_study_model

DESIGN = Path("docs/protocols/continuous-sphere-catch-study.json")
PIN = "e60f8227d267bf549e0ac94405c7977ed49884a48a3fbd8b7ebe1084f3208f28"
CODES = (
    "INSIDE",
    "OUTSIDE",
    "INDETERMINATE",
    "INDETERMINATE_GEOMETRY",
    "BACK_FACING",
    "OUT_OF_VIEW",
)
MODES = ("fixed", "stabilized")
CADENCES = ("native", "every_twentieth", "endpoints")


def _sha(p):
    return sha256(p.read_bytes()).hexdigest()


def _source(path, expected):
    if not path.is_file() or _sha(path) != expected:
        raise ValueError("original study source differs: " + path.name)
    return path


def _sample_indices(cadence):
    if cadence == "native":
        return np.arange(400)
    if cadence == "every_twentieth":
        return np.r_[np.arange(0, 400, 20), 399]
    if cadence == "endpoints":
        return np.array([0, 399])
    raise ValueError("unknown observation cadence")


def _early(raw, neutral, dt):
    for k in raw:
        if not np.array_equal(raw[k][:100], neutral[k][:100]):
            raise ValueError("sphere branches do not have a shared pre-withdrawal history")

    def measure(z):
        return np.rint((z[0] - z) * 4 / D).astype(int)

    z = raw["qpos"][:200, 2]
    y = measure(z)
    gravity = abs(float(mujoco.MjOption().gravity[2]))
    return obs.jaw_receipt(
        times=raw["time_ns"][:200].tolist(),
        y=y,
        neither=measure(neutral["qpos"][:, 2]),
        pads=raw["pad_normal"][:200],
        up=raw["pad_up"][:200],
        shared=True,
        ballistic_px=gravity * dt**2 * (50 * 51 / 2 - 1) / (D / 4),
    )["raw"][:2]


def interpret(subject, raw, neutral, origin, floor_z, dt):
    ticks = raw["time_ns"]
    if len(ticks) != 600 or not np.array_equal(np.diff(ticks), np.full(599, round(dt * 1e9))):
        raise ValueError("continuous native clock required")
    joints = raw["subject"]
    if len(joints) != 600 or len(set(joints)) != 1:
        raise ValueError("native subject continuity differs")
    early = _early(raw, neutral, dt)
    after = raw["qpos"][200:]
    z = after[:, 2]
    height = np.rint((z - D / 2 - floor_z) * 16 / D).astype(int)
    f = raw["interface_N"][200:]
    hits = np.flatnonzero(f.sum(axis=1) > 0)
    at = int(hits[0] + 200) if len(hits) else None
    drop = raw["qpos"][199, 2] - z
    info = {
        "subject": subject,
        "object_joint_id": int(joints[0]),
        "prefix": early,
        "first_plane_tick": at,
        "impact_downward_velocity_m_s": None if at is None else float(-raw["qvel"][at - 1, 2]),
        "final_postrelease_drop_m": float(drop[-1]),
        "maximum_postrelease_drop_m": float(drop.max()),
    }
    arrays = {"height_px": height}
    rows = []
    for mode in MODES:
        angles = [
            plant.marker_reading(row[:3], row[3:], origin, mode == "stabilized") for row in after
        ]
        codes = np.array([CODES.index(a["status"]) for a in angles], np.int8)
        arrays[mode + "_code"] = codes
        for k in ("center_uv", "tip_uv"):
            arrays[mode + "_" + k] = np.array([a.get(k, [-1, -1]) for a in angles], np.int32)
        for cadence in CADENCES:
            ids = _sample_indices(cadence)
            clock = ticks[ids + 200].tolist()
            selected = [angles[j] for j in ids]
            y = height[ids]
            for source, wire in (("keyed", f[:, 0]), ("general_as_target", f.sum(axis=1))):
                result = plant.observe(
                    [subject] * len(ids),
                    clock,
                    early,
                    selected,
                    y,
                    wire[ids].tolist(),
                    initial_subject=subject,
                )
                rows.append(
                    dict(
                        subject=subject,
                        camera=mode,
                        cadence=cadence,
                        wire=source,
                        samples=len(ids),
                        coverage=dict(Counter(a["status"] for a in selected)),
                        **result,
                    )
                )
    return info, rows, arrays


def _pins(source):
    protocol = json.loads(_source(DESIGN, PIN).read_bytes())
    named = protocol["sources"]
    gauge = json.loads(_source(source / "gauge.json", named["sphere_fixture"]).read_bytes())
    parent = json.loads(_source(source / "orientations.json", named["orientations"]).read_bytes())
    _source(source / "observer.json", named["observer_report"])
    quat = np.load(
        _source(source / "orientations.npy", parent["orientations_sha256"]), allow_pickle=False
    )
    return gauge, parent, quat, named


def _trajectory(path, digest):
    with np.load(_source(path, digest), allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def _difference(current, old):
    return {
        k: float(np.max(np.abs(a - b)))
        for k, a, b in [
            ("center_m", current["qpos"][:200, :3], old["center_after"]),
            ("quaternion", current["qpos"][:200, 3:], old["quaternion_after"]),
            ("pad_normal_N", current["pad_normal"][:200], old["normal_force"]),
            (
                "pad_up_N",
                current["pad_up"][:200],
                old["force_world"][:, :, 2].reshape(200, 2, 2).sum(axis=2),
            ),
            ("linear_velocity_m_s", current["qvel"][:200, :3], old["velocity_after"]),
        ]
    }


def _census(frames):
    return {
        "presentations": len(frames),
        "raw": {s: dict(Counter(r["raw"][i] for r in frames)) for i, s in enumerate(obs.STAGES)},
        "cumulative": dict(
            zip(
                obs.STAGES, [sum(r["cumulative"][i] for r in frames) for i in range(4)], strict=True
            )
        ),
        "frames": sum(r["samples"] for r in frames),
    }


def _trials(source, stage, gauge, parent, quat):
    settings = ModelSettings.from_yaml("configs/sim/cage.yaml")
    subjects = []
    observations = []
    prefix_errors = {}
    (stage / "native").mkdir()
    (stage / "observations").mkdir()
    for pair in gauge["pairs"]:
        tip = pair["tip_number"]
        [cross] = pair["crossings"]
        angle = cross["angle_rad"]
        center = np.array(cross["probes"]["tangent"]["center_m"])
        for orientation in parent["selected_cases"][str(tip)]["disjoint"]:
            rotation = rotation_matrix(quat[orientation])
            for mass in (0.12, 0.15):
                model, pins = compile_study_model(
                    Path(settings.xml),
                    settings,
                    loader=partial(
                        plant.CatchPlant, angle=angle, center=center, rotation=rotation, mass=mass
                    ),
                )
                if pins != parent["model"]:
                    raise ValueError("source model identity differs")
                for friction in ("native", "zero_setting"):
                    cond = f"p{tip}-s{orientation}-{round(1000 * mass)}-{friction}"
                    original = parent["condition_sets"][cond]["traces"]
                    old = _trajectory(source / (cond + "-receiver.npz"), original["receiver"])
                    oldref = _trajectory(source / (cond + "-neither.npz"), original["neither"])
                    ref = model.rollout("absent", "none", friction, neutral=True)
                    np.savez_compressed(stage / "native" / (cond + "-reference.npz"), **ref)
                    prefix_errors[cond] = {"neutral": _difference(ref, oldref)}
                    for support, spin in product(plant.SUPPORTS, plant.SPINS):
                        subject = f"{cond}-{support}-{spin}"
                        raw = model.rollout(support, spin, friction)
                        diffs = _difference(raw, old)
                        if (
                            "receiver" in prefix_errors[cond]
                            and prefix_errors[cond]["receiver"] != diffs
                        ):
                            raise ValueError("native branch changed pre-release source")
                        prefix_errors[cond]["receiver"] = diffs
                        info, readings, optical = interpret(
                            subject, raw, ref, center, model.floor_z, model.model.opt.timestep
                        )
                        np.savez_compressed(stage / "native" / (subject + ".npz"), **raw)
                        np.savez_compressed(stage / "observations" / (subject + ".npz"), **optical)
                        subjects.append(
                            dict(
                                condition=cond,
                                support=support,
                                spin=spin,
                                tip=tip,
                                orientation=orientation,
                                mass_kg=mass,
                                friction=friction,
                                sphere_initial_center_m=center.tolist(),
                                floor_z_m=float(model.floor_z),
                                source_receiver=original["receiver"],
                                source_neither=original["neither"],
                                **info,
                            )
                        )
                        observations.extend(readings)
    return subjects, observations, prefix_errors


def generate(source, out):
    source, out = Path(source), Path(out)
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    gauge, parent, quat, named = _pins(source)
    with TemporaryDirectory(dir=out.parent) as n:
        stage = Path(n) / "archive"
        stage.mkdir()
        subjects, rows, errors = _trials(source, stage, gauge, parent, quat)
        group = {i["subject"]: i for i in subjects}
        strata = defaultdict(list)
        for row in rows:
            s = group[row["subject"]]
            key = "/".join((s["support"], s["spin"], row["camera"], row["cadence"], row["wire"]))
            strata[key].append(row)
        report = {
            "scope": "SIMULATION_ONLY_NO_INSERTION_MECHANISM",
            "protocol": PIN,
            "sources": named,
            "models": parent["model"],
            "native_subjects": len(subjects),
            "neutral_twins": len(errors),
            "native_steps": 600 * len(subjects) + 200 * len(errors),
            "total": _census(rows),
            "full_vector_subjects": sorted({r["subject"] for r in rows if all(r["cumulative"])}),
            "strata": {k: _census(v) for k, v in sorted(strata.items())},
            "codes": CODES,
            "maximum_original_prefix_discrepancies": {
                k: max(
                    old[branch][k] for old in errors.values() for branch in ("receiver", "neutral")
                )
                for k in next(iter(errors.values()))["receiver"]
            },
            "measured_task1_insertions": 0,
            "software": {
                p.name: _sha(p) for p in (Path(__file__), Path(plant.__file__), Path(obs.__file__))
            },
        }
        for name, data in (("report.json", report), ("original_prefix.json", errors)):
            (stage / name).write_bytes(canonical_json_line(data))
        for name, data in (("subjects.jsonl", subjects), ("receipts.jsonl", rows)):
            (stage / name).write_bytes(b"".join(canonical_json_line(o) for o in data))
        write_manifest(stage)
        write_sha256sums(stage)
        _publish(stage, out)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = generate(args.sources, args.out)
    print(
        json.dumps(
            {k: report[k] for k in ("native_subjects", "neutral_twins", "native_steps", "total")},
            sort_keys=True,
        )
    )
