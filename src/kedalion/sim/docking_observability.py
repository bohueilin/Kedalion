"""Generate and independently read the synthetic Task 1 angular-visibility experiment."""

import argparse
import base64
import json
import math
import subprocess
import sys
import zlib
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from kedalion.bringup.training_view import _path, _publish, _read
from kedalion.evidence.bundle import verify_bundle, write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_line
from kedalion.sim import dock_pixels as dp

PROTOCOL = Path("docs/protocols/docking-observability-study.json")
PIN = "1a3188c97774e0b806aba248f878ed4ae340ae9ab72f7d3f9feea2fe37e57667"
D = math.degrees(math.atan2(1, 40))
OFFSETS = (-180, -30, -15 - D, -15, -15 + D, -7.5, 0, 7.5, 15 - D, 15, 15 + D, 30, 180)
SEQUENCES = {
    "forward": ([-7.5, 0, 7.5], [0, 1, 2]),
    "positive_only": ([7.5] * 3, [0, 1, 2]),
    "reverse": ([7.5, 0, -7.5], [0, 1, 2]),
    "wrap": ([165, 180, -165], [0, 1, 2]),
    "stationary": ([-7.5] * 3, [0, 1, 2]),
    "hidden_excursion": ([-7.5] * 3, [0, 1, 2]),
    "unknown_time": ([-7.5, 0, 7.5], [0, None, 2]),
    "reordered_time": ([-7.5, 0, 7.5], [0, 2, 1]),
}


def render(center, reference_deg, object_deg, appearance, *, height=0):
    """An orthographic dial projects (x,y,z) onto (x,-y) at either named height."""
    if height not in (0, 1) or appearance not in ("directed", "antipodal", "missing"):
        raise ValueError("unexpected synthetic height or appearance")
    cx, cy = center
    y, x = np.ogrid[: dp.HEIGHT, : dp.WIDTH]
    radius = np.hypot(x - cx, y - cy)
    image = np.full((dp.HEIGHT, dp.WIDTH, 3), 27, dtype=np.uint8)
    image[(abs(radius - 30) <= 0.5) | (abs(radius - 40) <= 0.5)] = (74, 80, 83)

    def dot(px, py, key):
        u, v = round(px), round(py)
        image[v - 1 : v + 2, u - 1 : u + 2] = dp.LEGEND[key]

    def tip(deg, r, key):
        a = math.radians(deg % 360)
        dot(cx + r * math.cos(a), cy - r * math.sin(a), key)

    dot(cx, cy, "center")
    tip(reference_deg, 30, "fixture")
    if appearance != "missing":
        tip(reference_deg + object_deg, 40, "object")
    if appearance == "antipodal":
        tip(reference_deg + object_deg + 180, 40, "object")
    return image


def _scene_frames(c, ref, images):
    cache = {}

    def frame(a, kind="directed", z=0):
        if (a, kind, z) not in cache:
            raw = dp.png_bytes(render(c, ref, a, kind, height=z))
            h = sha256(raw).hexdigest()
            images[h] = raw
            cache[a, kind, z] = h
        return cache[a, kind, z]

    return frame


def _source():
    if sha256(_read(PROTOCOL)).hexdigest() != PIN:
        raise ValueError("study protocol differs")
    images = {}
    stills = []
    movies = []
    for g in range(96, 128):
        rng = np.random.Generator(np.random.PCG64(1904 + g))
        c = (80 + rng.uniform(-10, 10), 60 + rng.uniform(-7.5, 7.5))
        ref = rng.uniform(-180, 180)
        if g == 96:
            ref = 172.5
        if g == 97:
            ref = -172.5
        frame = _scene_frames(c, ref, images)
        for a in OFFSETS:
            for kind in ("directed", "antipodal", "missing"):
                for z in (0, 1):
                    stills.append(
                        {
                            "group": g,
                            "reference_deg": ref,
                            "object_relative_deg": a,
                            "appearance": kind,
                            "height_units": z,
                            "png": frame(a, kind, z),
                        }
                    )
        for name, (angles, times) in SEQUENCES.items():
            movies.append(
                {
                    "group": g,
                    "history": name,
                    "times": times,
                    "frames": [frame(a) for a in angles],
                    "latent_between_samples": "rise to +7.5 degrees after slot 1, then return"
                    if name == "hidden_excursion"
                    else None,
                }
            )
    return images, stills, movies


def _worker(images):
    payload = b"".join(base64.b64encode(images[k]) + b"\n" for k in sorted(images))
    p = subprocess.run(
        [sys.executable, "-B", "-m", "kedalion.sim.dock_pixels"],
        input=payload,
        capture_output=True,
        check=True,
    )
    rows = [json.loads(line) for line in p.stdout.splitlines()]
    if [r["png_sha256"] for r in rows] != sorted(images):
        raise ValueError("pixel-only worker returned incomplete receipts")
    return {r["png_sha256"]: r for r in rows}


def _jsonl(rows):
    return b"".join(canonical_json_line(r) for r in rows)


def _summary(stills, movies, receipts):
    exposure = {}
    by_angle = {}
    mismatch = outside = 0
    lookup = {}
    angles = []
    for s in stills:
        k = s["appearance"]
        a = s["object_relative_deg"]
        m = receipts[s["png"]]
        status = m["status"]
        exposure.setdefault(k, Counter())[status] += 1
        by_angle.setdefault(str(a), {}).setdefault(k, Counter())[status] += 1
        lookup[s["group"], a, k, s["height_units"]] = s["png"]
        if m.get("angle_deg") is not None:
            delta = (a - m["angle_deg"] + 180) % 360 - 180
            outside += int(
                delta < m["offset_min_deg"] - 1e-12 or delta > m["offset_max_deg"] + 1e-12
            )
            mismatch += int(
                (status == "INSIDE" and abs(a) > 15) or (status == "OUTSIDE" and abs(a) <= 15)
            )
            angles.append(m["offset_max_deg"] - m["offset_min_deg"])
    movie_status = {}
    histories = {}
    sequence_rows = []
    for m in movies:
        status = dp.visible_bracket(m["times"], [receipts[h] for h in m["frames"]])
        movie_status.setdefault(m["history"], Counter())[status] += 1
        histories[m["group"], m["history"]] = m["frames"]
        sequence_rows.append(m | {"visible_bracket": status})
    ids = range(96, 128)
    decisive = sum(counts["INSIDE"] + counts["OUTSIDE"] for counts in exposure.values())
    summary = {
        "scope": "SIMULATION_ONLY_RUBRIC_OBSERVABILITY",
        "protocol_sha256": PIN,
        "groups": 32,
        "still_attempts": len(stills),
        "sequences": len(movies),
        "unique_pngs": len(receipts),
        "by_appearance": exposure,
        "by_planted_angle_deg": by_angle,
        "sequence_status": movie_status,
        "defined_intervals": len(angles),
        "interval_width_range_deg": [min(angles), max(angles)],
        "decisive_attempts": decisive,
        "unresolved_attempts": len(stills) - decisive,
        "false_decisive": mismatch,
        "truth_outside_interval": outside,
        "height_pairs_same_bytes": sum(
            lookup[g, a, k, 0] == lookup[g, a, k, 1] for g in ids for a in OFFSETS for k in exposure
        ),
        "antipodal_zero_half_turn_same_bytes": sum(
            lookup[g, 0, "antipodal", 0] == lookup[g, 180, "antipodal", 0] for g in ids
        ),
        "missing_tip_all_angles_same_bytes": sum(
            len({lookup[g, a, "missing", 0] for a in OFFSETS}) == 1 for g in ids
        ),
        "forward_positive_only_same_final": sum(
            histories[g, "forward"][-1] == histories[g, "positive_only"][-1] for g in ids
        ),
        "hidden_excursion_same_movies": sum(
            histories[g, "stationary"] == histories[g, "hidden_excursion"] for g in ids
        ),
    }
    return summary, sequence_rows


def generate(out):
    out = _path(out)
    if out.exists():
        raise FileExistsError(out)
    images, stills, movies = _source()
    receipts = _worker(images)
    result, scored = _summary(stills, movies, receipts)
    with TemporaryDirectory(dir=out.parent, prefix=".dock-angle-") as tmp:
        stage = Path(tmp) / "publish"
        stage.mkdir()
        (stage / "images").mkdir()
        for h, raw in images.items():
            (stage / "images" / (h + ".png")).write_bytes(raw)
        for name, rows in (
            ("stills", stills),
            ("movies", scored),
            ("receipts", list(receipts.values())),
        ):
            (stage / (name + ".jsonl")).write_bytes(_jsonl(rows))
        (stage / "report.json").write_bytes(canonical_json_line(result))
        write_manifest(stage)
        write_sha256sums(stage)
        _publish(stage, out)
    return result


def _independent(raw):
    # Independent read of the producer's fixed lossless encoding. No truth geometry enters here.
    n = int.from_bytes(raw[33:37], "big")
    rows = zlib.decompress(raw[41 : 41 + n])
    rgb = np.frombuffer(rows, np.uint8).reshape(120, 481)[:, 1:].reshape(120, 160, 3)
    centers = {}
    states = []
    for k, color in dp.LEGEND.items():
        y, x = np.nonzero(np.all(rgb == color, axis=2))
        if len(x) == 9:
            centers[k] = (float(sum(x)) / 9, float(sum(y)) / 9)
        elif len(x) == 0:
            states.append("MISSING")
        elif len(x) == 18:
            states.append("AMBIGUOUS")
        else:
            raise ValueError("independent palette component extent differs")
    if states:
        return {"status": "AMBIGUOUS" if "AMBIGUOUS" in states else "MISSING"}, centers
    cx, cy = centers["center"]
    f = (centers["fixture"][0] - cx, cy - centers["fixture"][1])
    o = (centers["object"][0] - cx, cy - centers["object"][1])

    def directed(a, b):
        return (
            math.degrees(math.atan2(a[0] * b[1] - a[1] * b[0], a[0] * b[0] + a[1] * b[1])) + 180
        ) % 360 - 180

    mid = directed(f, o)
    vals = [
        (directed((f[0] + i, f[1] + j), (o[0] + k, o[1] + dy)) - mid + 180) % 360 - 180
        for i in (-1, 1)
        for j in (-1, 1)
        for k in (-1, 1)
        for dy in (-1, 1)
    ]
    lo, hi = mid + min(vals), mid + max(vals)
    inside = -15 <= lo and hi <= 15
    outside = all(hi < a - 15 or lo > a + 15 for a in (-360, 0, 360))
    return {
        "status": "INSIDE" if inside else "OUTSIDE" if outside else "INDETERMINATE",
        "angle_deg": mid,
        "offset_min_deg": min(vals),
        "offset_max_deg": max(vals),
    }, centers


def verify(run):
    run = _path(run)
    if verify_bundle(run):
        raise ValueError("study archive digest differs")
    manifest = _read(run / "manifest.json")
    images, stills, movies = _source()
    names = {
        "report.json",
        "stills.jsonl",
        "movies.jsonl",
        "receipts.jsonl",
        *(f"images/{h}.png" for h in images),
    }
    if set(json.loads(manifest)["files"]) != names:
        raise ValueError("study payload inventory differs")
    rows = [json.loads(s) for s in _read(run / "receipts.jsonl").splitlines()]
    if [r["png_sha256"] for r in rows] != sorted(images):
        raise ValueError("receipt image order differs")
    for r in rows:
        h = r["png_sha256"]
        raw = _read(run / "images" / (h + ".png"))
        if raw != images[h]:
            raise ValueError("regenerated pixels differ")
        alternative, centers = _independent(raw)
        if r["status"] != alternative["status"] or any(
            not math.isclose(r[k], v, abs_tol=1e-10, rel_tol=1e-12)
            for k, v in alternative.items()
            if k != "status"
        ):
            raise ValueError("independent angle receipt differs")
        if any(r["markers"][k]["uv"] != list(pt) for k, pt in centers.items()):
            raise ValueError("independent marker receipt differs")
    actual = _worker(images)
    if _jsonl(actual.values()) != _read(run / "receipts.jsonl"):
        raise ValueError("pixel-only receipt differs")
    result, scored = _summary(stills, movies, actual)
    if (
        _jsonl(stills) != _read(run / "stills.jsonl")
        or _jsonl(scored) != _read(run / "movies.jsonl")
        or canonical_json_line(result) != _read(run / "report.json")
    ):
        raise ValueError("study ordering, timestamps or report differs")
    if manifest != _read(run / "manifest.json") or verify_bundle(run):
        raise ValueError("archive changed during replay")
    return {"report": result, "independent_pngs": len(actual)}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    for cmd, flag in [("generate", "--out"), ("verify", "--run")]:
        sub.add_parser(cmd).add_argument(flag, required=True, type=Path)
    a = p.parse_args(argv)
    try:
        result = generate(a.out) if a.cmd == "generate" else verify(a.run)
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.CalledProcessError,
        zlib.error,
    ) as e:
        print(f"Dock study refused: {e}", file=sys.stderr)
        return 2
    print(canonical_json_line(result).decode().rstrip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
