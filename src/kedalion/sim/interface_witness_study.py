"""Capture and score registered optical views of the normalized two-aperture fixture."""

import argparse
import base64
import io
import json
import math
import subprocess
import sys
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from kedalion.bringup.training_view import _publish
from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_line
from kedalion.sim import interface_witness as witness
from kedalion.sim.dock_pixels import HEIGHT, LEGEND, WIDTH, png_bytes

DESIGN = Path("docs/protocols/interface-witness-study.json")
PIN = "c433e2727824468f4389604c52a852b9719836786f9a7a89d4c90c24796155a5"
TICKS = (200, 400, 600, 800)
CORNERS = ((-48, -24), (48, -24), (-48, 24), (48, 24))


def checked_bytes(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"source digest differs for {path.name}")
    return raw


def cameras(group):
    rng = np.random.Generator(np.random.PCG64(group))
    return [
        (rng.uniform(-math.pi, math.pi), rng.uniform(0.9, 1), *rng.uniform(-3, 3, size=2))
        for _ in range(2)
    ]


def top(camera, selected, condition, guide_rad, *, reference=False):
    """Rasterize external markers. The board coordinates describe scene construction only."""
    angle, scale, dx, dy = camera
    image = np.full((HEIGHT, WIDTH, 3), 27, np.uint8)
    c, s = scale * math.cos(angle), scale * math.sin(angle)

    def project(x, y):
        return round(80 + dx + c * x - s * y), round(60 + dy + s * x + c * y)

    def dot(x, y, rgb):
        u, v = project(x, y)
        image[v - 1 : v + 2, u - 1 : u + 2] = rgb

    active = 1 - selected if condition in ("other", "other_copy") else selected
    for i, (x, y) in enumerate(CORNERS):
        if reference or condition != "anchor_occluded" or i != 3:
            dot(x, y, witness.ANCHORS[i])
    for i, nominal in enumerate((-24, 24)):
        x = nominal + 6 * (not reference and i == active and condition == "moved_aperture")
        u, v = project(x, 0)
        visible = reference or i != active or condition != "collar_missing"
        if visible:
            is_gold = i == selected or (not reference and condition == "other_copy")
            finish = witness.FINISHES["gold" if is_gold else "gray"]
            ys, xs = np.ogrid[-7:8, -7:8]
            radius = xs**2 + ys**2
            image[v - 7 : v + 8, u - 7 : u + 8][(25 <= radius) & (radius <= 49)] = finish
        if reference:
            if i == selected and condition != "reference_missing":
                dot(x, 0, LEGEND["center"])
            continue
        dot(x + 14 * math.cos(guide_rad), -14 * math.sin(guide_rad), LEGEND["fixture"])
        if i == active and condition != "article_occluded":
            axis = x + (6 if condition == "off_axis" else 0)
            dot(axis, 0, LEGEND["center"])
            dot(axis + 20, 0, LEGEND["object"])
    return png_bytes(image)


def side(height):
    image = np.full((HEIGHT, WIDTH, 3), 27, np.uint8)
    v = 96 - round(16 * height)
    image[95:98, 23:26] = LEGEND["fixture"]
    if 1 <= v < HEIGHT - 1:
        image[v - 1 : v + 2, 79:82] = LEGEND["center"]
    return png_bytes(image)


def member(folder, raw):
    key = sha256(raw).hexdigest()
    path = folder / (key + ".png")
    if not path.exists():
        path.write_bytes(raw)
    return key


def _load_npz(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        return dict(archive)


def _snapshot(source, selected):
    row = selected
    native = _load_npz(checked_bytes(source / "truth" / (row["native"] + ".npz"), row["native"]))
    signal = _load_npz(checked_bytes(source / "signals" / (row["signal"] + ".npz"), row["signal"]))
    checked_bytes(source / "models" / (row["scene"] + ".xml"), row["scene"])
    quat = native["guide_quat"]
    angle = np.arctan2(
        2 * (quat[:, 0] * quat[:, 3] + quat[:, 1] * quat[:, 2]),
        1 - 2 * (quat[:, 2] ** 2 + quat[:, 3] ** 2),
    )
    if not (
        np.array_equal(signal["time_ticks"], np.arange(1, 801))
        and np.array_equal(np.rint(16 * native["qpos"]), signal["ruler_px"])
        and np.allclose(angle, signal["angle_rad"], rtol=0, atol=1e-14)
    ):
        raise ValueError("native optics and observed clock/guide/ruler disagree")
    return native["qpos"], angle


def _read_pixels(images):
    keys = sorted(images)
    payload = b"".join(
        role.encode() + b" " + base64.b64encode(images[role, key]) + b"\n" for role, key in keys
    )
    process = subprocess.run(
        [sys.executable, "-B", "-m", "kedalion.sim.interface_witness"],
        input=payload,
        capture_output=True,
        check=True,
    )
    decoded = [json.loads(line) for line in process.stdout.splitlines()]
    if [(role, key) for role, key, _ in decoded] != keys:
        raise ValueError("anonymous pixel readback incomplete")
    return {(role, key): receipt for role, key, receipt in decoded}


def summarize(rows):
    by_condition = {}
    groups = {}
    for row in rows:
        groups.setdefault(row["group"], {})[row["condition"]] = row
        tally = by_condition.setdefault(
            row["condition"],
            {key: Counter() for key in ("identity", "local_finish", "angle", "episode_status")},
        )
        primary = row["samples"][1]["receipt"]
        for key in tally:
            tally[key][primary["angle"]["status"] if key == "angle" else primary[key]] += 1
    aliases = {}
    for name in next(iter(groups.values())):
        equal = Counter()
        for conditions in groups.values():
            a, b = conditions["target"], conditions[name]
            top_equal = a["ref"] == b["ref"] and [s["top"] for s in a["samples"]] == [
                s["top"] for s in b["samples"]
            ]
            side_equal = [s["side"] for s in a["samples"]] == [s["side"] for s in b["samples"]]
            equal["pairs"] += 1
            equal["same_top_and_reference"] += int(top_equal)
            equal["same_top_side_and_reference"] += int(top_equal and side_equal)
            available = b["signal"] is not None
            equal["response_available"] += int(available)
            equal["same_complete_response"] += int(available and a["signal"] == b["signal"])
            equal["same_all"] += int(top_equal and side_equal and a["signal"] == b["signal"])
        aliases[name] = equal
    return {
        "groups": len(groups),
        "episodes": len(rows),
        "samples": sum(len(r["samples"]) for r in rows),
        "primary_tick": 400,
        "by_condition": by_condition,
        "paired_with_target": aliases,
    }


def generate(source, out):
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    design = json.loads(checked_bytes(DESIGN, PIN))
    for key in ("report", "manifest"):
        checked_bytes(source / (key + ".json"), design["source"][key])
    roster = checked_bytes(source / "truth_index.jsonl", design["source"]["truth_index"])
    trials = {}
    for line in roster.splitlines():
        row = json.loads(line)
        key = tuple(row[k] for k in ("world", "mass", "gap", "start", "turn", "load"))
        if key in trials:
            raise ValueError("duplicate source program")
        trials[key] = row
    with TemporaryDirectory(dir=out.parent) as temp:
        stage = Path(temp) / "publish"
        image_dir = stage / "images"
        image_dir.mkdir(parents=True)
        images = {}
        rows = []

        def record(role, raw):
            key = member(image_dir, raw)
            images[role, key] = raw
            return key

        factors = product((1, 2), (0.125, 0.25), (0, 45, 90), (0, 90))
        for group, motion in enumerate(factors, start=2304):
            refcam, epcam = cameras(group)
            selected = group % 2
            originals = {w: trials[w, *motion, 2] for w in ("keeper", "coindexed_obstacle", "open")}
            streams = {w: _snapshot(source, v) for w, v in originals.items()}
            for case in design["conditions"]:
                world = {"same_site_insert": "coindexed_obstacle", "open_guide": "open"}.get(
                    case, "keeper"
                )
                trajectory = originals[world]
                height, angle = streams[world]
                ref = record("top", top(refcam, selected, case, 0, reference=True))
                samples = []
                for tick in TICKS:
                    k = tick - 1
                    samples.append(
                        {
                            "tick": tick,
                            "top": record("top", top(epcam, selected, case, angle[k])),
                            "side": record(
                                "side", side(height[k] + (case == "raised_optical_twin"))
                            ),
                        }
                    )
                rows.append(
                    {
                        "group": group,
                        "condition": case,
                        "ref": ref,
                        "samples": samples,
                        "parent_trial": trajectory["trial"],
                        "native": trajectory["native"],
                        "scene": trajectory["scene"],
                        "signal": None if case == "raised_optical_twin" else trajectory["signal"],
                    }
                )
        observations = _read_pixels(images)
        for row in rows:
            for sample in row["samples"]:
                sample["receipt"] = (
                    witness.compare(
                        observations["top", row["ref"]], observations["top", sample["top"]]
                    )
                    | observations["side", sample["side"]]
                )
        (stage / "trials.jsonl").write_bytes(b"".join(canonical_json_line(r) for r in rows))
        measurements = [[r, h, v] for (r, h), v in sorted(observations.items())]
        (stage / "measurements.jsonl").write_bytes(
            b"".join(canonical_json_line(r) for r in measurements)
        )
        report = summarize(rows) | {
            "protocol": PIN,
            "source": design["source"],
            "distinct_optical_images": len(images),
        }
        (stage / "report.json").write_bytes(canonical_json_line(report))
        write_manifest(stage)
        write_sha256sums(stage)
        _publish(stage, out)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    print(canonical_json_line(generate(args.source, args.out)).decode().rstrip())


if __name__ == "__main__":
    main()
