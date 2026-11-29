"""Compare ideal independent cue channels for two distinct synthetic Task 1 proxy subjects."""

from __future__ import annotations

import argparse
import io
import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import mujoco
import numpy as np

from kedalion.bringup.training_view import _publish
from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_line
from kedalion.sim import custody_seating_observer as obs
from kedalion.sim import dock_pixels as dp
from kedalion.sim.docking_observability import render

DESIGN = Path("docs/protocols/custody-seating-study.json")
PIN = "726576c76335a62e6a93224d232fe2162b3cef2657088e3408d5227c07e2aba6"
DIAL = Path("docs/protocols/docking-observability-study.json")
XML = Path("third_party/menagerie/robotstudio_so101/so101.xml")
DIAMETER = 0.058  # Same generated spherical gauge and illustrative article scale.
HISTORIES = {
    "stationary": [-7.5] * 5,
    "excursion": [-7.5, -7.5, 7.5, -7.5, -7.5],
    "forward": [-7.5, -7.5, 0, 7.5, 7.5],
    "reverse": [7.5, 7.5, 0, -7.5, -7.5],
}
CLOCKS = ("full", "endpoints", "unknown", "reversed")
SUPPORTS = ("seat", "coincident_stand", "raised_stand")
DOCK_CONTROLS = (
    "complete",
    "side_missing",
    "side_ambiguous",
    "unkeyed_switch",
    "wrong_interface_key",
)
JAW_CONTROLS = ("complete", "load_dropout", "range_dropout", "unknown_time")
BRANCHES = ("both", "donor", "receiver", "neither", "receiver_from_start")


def _sha(data):
    return sha256(data).hexdigest()


def read_protocol(path):
    data = path.read_bytes()
    protocol = json.loads(data)
    packaged = _sha(data)
    semantic = _sha(canonical_json_line(protocol))
    # The prospective copy has one extra trailing space on its controls-array line.
    # Both raw copies have the same canonical JSON digest.
    if (
        packaged != "7378184190880351f9717d84d31d502f311792b06573fc65552667e67393563d"
        or semantic != "ed4fbb6b96cafc67e98afae58932a3843a0bdb3edbc30d8b2cada9245d8ddf2c"
    ):
        raise ValueError("study protocol differs")
    return protocol, {
        "protocol_sha256": PIN,
        "packaged_protocol_sha256": packaged,
        "protocol_semantic_sha256": semantic,
    }


def _lines(path, rows):
    with path.open("xb") as stream:
        for row in rows:
            stream.write(canonical_json_line(row))


def native_support(support):
    if support not in SUPPORTS:
        raise ValueError("unknown article support fixture")
    r, h = DIAMETER / 2, DIAMETER / 4
    stand_z = r if support == "raised_stand" else 0
    seat_active = int(support == "seat")
    stand_active = 1 - seat_active
    xml = f"""<mujoco model="marked article contact proxy">
    <worldbody>
      <geom name="seat" type="plane" size="1 1 0.01" contype="{seat_active}" conaffinity="0"/>
      <geom name="stand" type="plane" size="1 1 0.01" pos="0 0 {stand_z}"
            contype="{stand_active}" conaffinity="0"/>
      <body name="article" pos="0 0 {h + DIAMETER}">
        <joint type="slide" axis="0 0 1"/>
        <geom name="base" type="cylinder" size="{r} {h}" mass="0.12" contype="0" conaffinity="1"/>
      </body>
    </worldbody></mujoco>"""
    m = mujoco.MjModel.from_xml_string(xml)
    d = mujoco.MjData(m)
    mujoco.mj_step(m, d, nstep=1000)
    rows = defaultdict(list)
    for _ in range(5):
        mujoco.mj_step(m, d)
        # Geometry and solved reaction share the pre-integration state of this solver tick.
        names = []
        forces = {"seat": 0.0, "stand": 0.0}
        for j in range(d.ncon):
            w = np.zeros(6)
            mujoco.mj_contactForce(m, d, j, w)
            pair = [m.geom(g).name for g in d.contact[j].geom]
            [target] = [name for name in pair if name != "base"]
            names.append({"pair": pair, "normal_N": float(w[0])})
            forces[target] += w[0]
        rows["time_ns"].append(round((d.time - m.opt.timestep) * 1e9))
        rows["bottom_m"].append(float(d.geom("base").xpos[2] - h))
        rows["contacts"].append(names)
        for key in forces:
            rows[key + "_force_N"].append(float(forces[key]))
    if any(w.number for w in d.warning):
        raise ValueError("native support solver reported a warning")
    return dict(rows, scene_xml=xml, timestep_s=m.opt.timestep)


def side_view(z, jitter, control):
    image = np.zeros((dp.HEIGHT, dp.WIDTH, 3), dtype=np.uint8)

    def dot(u, v, color):
        v = round(v)
        image[v - 1 : v + 2, u - 1 : u + 2] = color

    y = 60 + jitter
    dot(30, y, obs.COLORS["datum"])
    if control != "side_missing":
        dot(100, y - z * 16 / DIAMETER, obs.COLORS["article"])
    if control == "side_ambiguous":
        dot(100, y + 24, obs.COLORS["article"])
    return image


def _schedule(clock, times):
    ids = [0, 4] if clock == "endpoints" else list(range(5))
    t = [times[j] for j in ids]
    if clock == "unknown":
        t[2] = None
    if clock == "reversed":
        t.reverse()
    return ids, t


def dock_population(groups=range(96, 128)):
    native = {k: native_support(k) for k in SUPPORTS}
    images, angles, depths, rows = {}, {}, {}, []

    def save_image(im, decoder, cache):
        raw = dp.png_bytes(im)
        h = _sha(raw)
        if h not in cache:
            cache[h] = decoder(raw)
            images[h] = raw
        return h

    for group in groups:
        rng = np.random.Generator(np.random.PCG64(1904 + group))
        center = (80 + rng.uniform(-10, 10), 60 + rng.uniform(-7.5, 7.5))
        ref = rng.uniform(-180, 180)
        if group in (96, 97):
            ref = 172.5 if group == 96 else -172.5
        top = {
            a: save_image(render(center, ref, a, "directed"), dp.decode_png, angles)
            for a in (-7.5, 0, 7.5)
        }
        jitter = center[1] - round(center[1])
        for support, n in native.items():
            for control in DOCK_CONTROLS:
                side = [
                    save_image(side_view(z, jitter, control), obs.side_receipt, depths)
                    for z in n["bottom_m"]
                ]
                specialized = control not in ("unkeyed_switch", "wrong_interface_key")
                channel = "general" if control == "unkeyed_switch" else "seat"
                force = (
                    n["seat_force_N"]
                    if specialized
                    else np.add(n["seat_force_N"], n["stand_force_N"]).tolist()
                )
                for history, trajectory in HISTORIES.items():
                    for clock in CLOCKS:
                        ids, times = _schedule(clock, n["time_ns"])
                        tops = [top[trajectory[i]] for i in ids]
                        sides = [side[i] for i in ids]
                        pressure = {"interface": channel, "forces": [force[i] for i in ids]}
                        receipt = obs.dock_receipt(
                            times, [angles[h] for h in tops], [depths[h] for h in sides], pressure
                        )
                        rows.append(
                            dict(
                                group=group,
                                support=support,
                                control=control,
                                history=history,
                                clock=clock,
                                times_ns=times,
                                top=tops,
                                side=sides,
                                pressure=pressure,
                                **receipt,
                            )
                        )
    return {"rows": rows, "images": images, "angles": angles, "depths": depths, "native": native}


def _pinned_npz(path, digest):
    data = path.read_bytes()
    if _sha(data) != digest:
        raise ValueError(f"native trace digest mismatch for {path.name}")
    with np.load(io.BytesIO(data), allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def _channels(a):
    n = len(a["time_after"])
    if n != 200 or a["center_after"].shape != (n, 3) or a["force_world"].shape != (n, 4, 3):
        raise ValueError("native sphere channel count mismatch")
    meters_per_pixel = DIAMETER / 4
    t = np.rint(a["time_after"] * 1e9).astype(np.int64)
    if min(np.diff(t)) <= 0 or len(set(np.diff(t))) != 1:
        raise ValueError("sphere capture clock is irregular")
    y = np.rint((a["center_after"][0, 2] - a["center_after"][:, 2]) / meters_per_pixel).astype(int)
    dt = float((t[1] - t[0]) * 1e-9)
    k = n // 4
    g = abs(float(mujoco.MjOption().gravity[2]))  # SO-101 uses the native default gravity.
    return dict(
        time_ns=t,
        y=y,
        pads=a["normal_force"],
        up=a["force_world"][:, :, 2].reshape(n, 2, 2).sum(axis=2),
        ballistic_px=g * dt**2 * (k * (k + 1) / 2 - 1) / meters_per_pixel,
        dt=dt,
    )


def jaw_population(source, parent):
    rows, index, sensor = [], [], defaultdict(list)
    for name, cond in sorted(parent["condition_sets"].items()):
        traces = {b: _pinned_npz(source / f"{name}-{b}.npz", cond["traces"][b]) for b in BRANCHES}
        channels = {b: _channels(a) for b, a in traces.items()}
        neutral, mate = traces["neither"], channels["neither"]
        for branch, a in traces.items():
            ch = channels[branch]
            h = len(ch["y"]) // 2
            shared = all(np.array_equal(a[k][:h], neutral[k][:h]) for k in a)
            if shared == (branch == "receiver_from_start"):
                raise ValueError(
                    "matched intervention prefix differs from its experimental identity"
                )
            row = dict(
                condition=name,
                source_sha256=cond["traces"][branch],
                branch=branch,
                geometry=cond["class"],
                friction=cond["friction"],
                tip=cond["tip"],
                orientation=cond["index"],
                mass_kg=cond["mass_kg"],
                shared=shared,
                ballistic_px=ch["ballistic_px"],
                sensor_index=len(index),
            )
            index.append(row)
            for k in ("time_ns", "y", "pads", "up"):
                sensor[k].append(ch[k])
            controls = (
                (*JAW_CONTROLS, "borrowed_receiver_on_neither")
                if branch == "neither"
                else JAW_CONTROLS
            )
            for control in controls:
                tapped = channels["receiver"] if control == "borrowed_receiver_on_neither" else ch
                y = None if control == "range_dropout" else ch["y"]
                pads, up = (
                    (None, None) if control == "load_dropout" else (tapped["pads"], tapped["up"])
                )
                times = ch["time_ns"].tolist()
                if control == "unknown_time":
                    times[h] = None
                receipt = obs.jaw_receipt(
                    times=times,
                    y=y,
                    neither=mate["y"],
                    pads=pads,
                    up=up,
                    ballistic_px=ch["ballistic_px"],
                    shared=shared,
                )
                motion = a["center_after"][h - 1, 2] - a["center_after"][-1, 2]
                impulse = None if up is None else (up[h:].sum(axis=0) * ch["dt"]).tolist()
                rows.append(
                    dict(
                        sensor_index=row["sensor_index"],
                        control=control,
                        post_drop_m=float(motion),
                        observed_post_impulse_Ns=impulse,
                        **receipt,
                    )
                )
    return rows, index, sensor


def census(rows):
    counts = [Counter() for _ in obs.STAGES]
    cumulative = [0] * 4
    n = 0
    for row in rows:
        n += 1
        for i, status in enumerate(row["raw"]):
            counts[i][status] += 1
            cumulative[i] += int(row["cumulative"][i])
    return {
        "presentations": n,
        "stages": {stage: dict(counts[i]) for i, stage in enumerate(obs.STAGES)},
        "cumulative_witnessed": dict(zip(obs.STAGES, cumulative, strict=True)),
    }


def generate(source, out):
    out = Path(out)
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    src = Path(source)
    protocol, bindings = read_protocol(DESIGN)
    if _sha(DIAL.read_bytes()) != protocol["parents"]["dial_design"]:
        raise ValueError("study protocol differs")
    parent_bytes = (src / "report.json").read_bytes()
    if _sha(parent_bytes) != protocol["parents"]["paired_jaw_report"]:
        raise ValueError("native jaw parent differs")
    parent = json.loads(parent_bytes)
    if _sha(XML.read_bytes()) != parent["model"]["xml_sha256"]:
        raise ValueError("native jaw source XML differs")
    jaw, index, sensor = jaw_population(src, parent)
    dock = dock_population()
    with TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "result"
        stage.mkdir()
        (stage / "images").mkdir()
        for h, data in dock["images"].items():
            (stage / "images" / (h + ".png")).write_bytes(data)
        _lines(stage / "dock.jsonl", dock["rows"])
        _lines(stage / "jaw.jsonl", jaw)
        _lines(stage / "jaw_subjects.jsonl", index)
        np.savez_compressed(stage / "jaw_channels.npz", **sensor)
        for name, v in [
            ("native_dock", dock["native"]),
            ("top_receipts", dock["angles"]),
            ("side_receipts", dock["depths"]),
        ]:
            (stage / (name + ".json")).write_bytes(canonical_json_line(v))
        report = {
            "scope": "SIMULATION_ONLY_TWO_DISTINCT_PROXY_SUBJECTS",
            **bindings,
            "parents": protocol["parents"],
            "jaw_source_model": parent["model"],
            "native_dock_engine": mujoco.mj_versionString(),
            "jaw_traces": len(index),
            "native_jaw_steps": sum(len(x) for x in sensor["y"]),
            "dock_presentations": len(dock["rows"]),
            "unique_pngs": len(dock["images"]),
            "jaw_by_control": {
                c: census(r for r in jaw if r["control"] == c)
                for c in (*JAW_CONTROLS, "borrowed_receiver_on_neither")
            },
            "dock_by_control": {
                c: census(r for r in dock["rows"] if r["control"] == c) for c in DOCK_CONTROLS
            },
            "jaw_by_geometry_and_friction": {},
            "dock_by_clock_and_support": {},
            "source_sha256": {
                p.name: _sha(p.read_bytes())
                for p in (
                    Path(__file__),
                    Path(obs.__file__),
                    Path(dp.__file__),
                    Path(__file__).with_name("marker_raster.py"),
                    Path(__file__).with_name("docking_observability.py"),
                )
            },
            "complete_task1_episodes_observed": 0,
        }
        for r in index:
            key = f"{r['geometry']}/{r['friction']}"
            if key not in report["jaw_by_geometry_and_friction"]:
                report["jaw_by_geometry_and_friction"][key] = census(
                    o
                    for o in jaw
                    if o["control"] == "complete"
                    and index[o["sensor_index"]]["geometry"] == r["geometry"]
                    and index[o["sensor_index"]]["friction"] == r["friction"]
                )
        for support in SUPPORTS:
            for clock in CLOCKS:
                report["dock_by_clock_and_support"][f"{support}/{clock}"] = census(
                    r
                    for r in dock["rows"]
                    if r["clock"] == clock
                    and r["support"] == support
                    and r["control"] == "complete"
                )
        (stage / "report.json").write_bytes(canonical_json_line(report))
        write_manifest(stage)
        write_sha256sums(stage)
        _publish(stage, out)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    inputs = parser.parse_args()
    print(json.dumps(generate(inputs.source, inputs.out), sort_keys=True))
