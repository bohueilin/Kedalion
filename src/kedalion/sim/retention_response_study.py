"""Run the preregistered normalized keeper/obstruction/stiction study and blind sensor reader."""

import argparse
import io
import json
import math
import subprocess
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations, product
from pathlib import Path
from tempfile import TemporaryDirectory

import mujoco
import numpy as np

from kedalion.bringup.training_view import _publish
from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_line
from kedalion.sim import retention_observer as reader
from kedalion.sim import retention_response as model

DESIGN = Path("docs/protocols/retention-response-study.json")
PIN = "5fbe5eb6af8b32e8ac4a1310c6f4a03a2a712bfd7f8dbe11a5663662808ced73"


def _digest(b):
    return sha256(b).hexdigest()


def _identity(values):
    return _digest(canonical_json_line([PIN, *values]))


def _pack(fields):
    buf = io.BytesIO()
    np.savez_compressed(buf, **fields)
    return buf.getvalue()


def _member(path, data, ext):
    h = _digest(data)
    target = path / (h + ext)
    if not target.exists():
        target.write_bytes(data)
    return h


def _write_rows(path, rows):
    with path.open("xb") as f:
        for r in rows:
            f.write(canonical_json_line(r))


def check_schedule(rows):
    blocks = defaultdict(list)
    seen = set()
    for r in rows:
        if r["trial"] in seen:
            raise ValueError("duplicate scheduled trial")
        seen.add(r["trial"])
        blocks[r["block"]].append((r["turn"], r["load"]))
    grid = set(product(model.TURNS, model.LOADS))
    if not blocks or any(len(v) != len(grid) or set(v) != grid for v in blocks.values()):
        raise ValueError("incomplete or repeated trial in the public schedule")
    return blocks


def _paired(schedule, receipts):
    check_schedule(schedule)
    groups = defaultdict(dict)
    for row in schedule:
        r = receipts[row["signal"]]["complete"]
        if not (
            r["clock_present"]
            and math.isclose(r["start_deg"], row["initial_deg"], abs_tol=1e-12)
            and math.isclose(r["turn_deg"], row["turn"], abs_tol=1e-12)
            and r["load"] == row["applied_load"]
        ):
            raise ValueError("observed program disagrees with the scheduled index/load/clock")
        groups[row["block"]][row["turn"], row["load"]] = row
    rows = []
    for items in groups.values():

        def pair(a, b, axis):
            for control in reader.CONTROL:
                result = reader.contrast(
                    (a["block"], receipts[a["signal"]][control]),
                    (b["block"], receipts[b["signal"]][control]),
                    axis,
                )
                rows.append(
                    dict(
                        block=a["block"],
                        axis=axis,
                        control=control,
                        baseline=a["trial"],
                        other=b["trial"],
                        **result,
                    )
                )

        for scale in model.LOADS:
            for turn in (-90, 90):
                pair(items[0, scale], items[turn, scale], "index")
        for turn in model.TURNS:
            pair(items[turn, 2], items[turn, 4], "load")
    return rows


def collect(
    out,
    *,
    worlds=model.WORLDS,
    masses=model.MASSES,
    clearances=model.CLEARANCES,
    starts=model.STARTS,
):
    out = Path(out)
    out.mkdir()
    for name in ("signals", "truth", "models"):
        (out / name).mkdir()
    schedule = []
    truth = []
    for world, mass, gap, start in product(worlds, masses, clearances, starts):
        block = _identity([world, mass, gap, start])
        for turn, scale in product(model.TURNS, model.LOADS):
            data = model.trial(world, mass, gap, start, turn, scale)
            trial = _identity([block, turn, scale])
            signal = _member(out / "signals", _pack(data["observed"]), ".npz")
            source = _member(out / "models", data["scene_xml"].encode(), ".xml")
            archive = _member(out / "truth", _pack(data["native"]), ".npz")
            schedule.append(
                dict(
                    trial=trial,
                    block=block,
                    turn=turn,
                    load=scale,
                    initial_deg=start,
                    applied_load=mass * scale,
                    signal=signal,
                )
            )
            truth.append(
                dict(
                    trial=trial,
                    block=block,
                    world=world,
                    mass=mass,
                    gap=gap,
                    start=start,
                    turn=turn,
                    load=scale,
                    native=archive,
                    scene=source,
                    signal=signal,
                )
            )
    # The child receives only an anonymous directory. Mechanism names and trial joins are
    # written after it exits and never form part of its argument or sensor-file inventory.
    p = subprocess.run(
        [sys.executable, "-B", "-m", "kedalion.sim.retention_observer", "."],
        cwd=out / "signals",
        check=True,
        capture_output=True,
    )
    receipts = json.loads(p.stdout)
    if set(receipts) != {r["signal"] for r in schedule}:
        raise ValueError("incomplete anonymous sensor readout")
    contrasts = _paired(schedule, receipts)
    truth_id = {a["trial"]: a for a in truth}
    lookup = {(r["world"], r["mass"], r["gap"], r["start"], r["turn"], r["load"]): r for r in truth}
    aliases = {}
    for left, right in combinations(worlds, 2):
        matched = [
            (lookup[left, *x]["signal"], lookup[right, *x]["signal"])
            for x in product(masses, clearances, starts, model.TURNS, model.LOADS)
        ]
        aliases[left + "/" + right] = {
            "equal": sum(a == b for a, b in matched),
            "matched": len(matched),
        }
    contrast_counts = defaultdict(Counter)
    for r in contrasts:
        trial = truth_id[r["other"]]
        key = f"{trial['world']}/{r['axis']}/{r['control']}"
        contrast_counts[key][r["status"]] += 1
    motion = defaultdict(Counter)
    for t in truth:
        for c, o in receipts[t["signal"]].items():
            motion[t["world"] + "/" + c][o["motion"]] += 1
    report = {
        "scope": "NORMALIZED_MECHANISM_RESPONSE_SIMULATION_ONLY",
        "protocol": PIN,
        "parent": json.loads(DESIGN.read_text())["parent"],
        "engine": mujoco.mj_versionString(),
        "native_trials": len(schedule),
        "native_steps": len(schedule) * 800,
        "anonymous_packets": len(receipts),
        "observer_presentations": len(schedule) * len(reader.CONTROL),
        "paired_contrasts": len(contrasts),
        "whole_signal_alias_pairs": aliases,
        "contrasts_by_world": contrast_counts,
        "motion_by_world": motion,
        "software": {
            path.name: _digest(path.read_bytes())
            for path in (Path(__file__), Path(model.__file__), Path(reader.__file__))
        },
        "physical_fixtures_measured": 0,
    }
    _write_rows(out / "public_schedule.jsonl", schedule)
    _write_rows(out / "truth_index.jsonl", truth)
    (out / "blind_readouts.json").write_bytes(canonical_json_line(receipts))
    _write_rows(out / "contrasts.jsonl", contrasts)
    (out / "report.json").write_bytes(canonical_json_line(report))
    return report


def generate(parent, out):
    out = Path(out)
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    design = DESIGN.read_bytes()
    if _digest(design) != PIN:
        raise ValueError("prospective study differs")
    if (
        _digest(Path(parent).read_bytes())
        != json.loads(design)["parent"]["continuous_sphere_report"]
    ):
        raise ValueError("parent continuous-sphere report differs")
    with TemporaryDirectory(dir=out.parent) as n:
        stage = Path(n) / "result"
        report = collect(stage)
        write_manifest(stage)
        write_sha256sums(stage)
        _publish(stage, out)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent-report", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    report = generate(a.parent_report, a.out)
    print(
        json.dumps(
            {
                k: report[k]
                for k in (
                    "native_trials",
                    "native_steps",
                    "anonymous_packets",
                    "observer_presentations",
                    "paired_contrasts",
                )
            },
            sort_keys=True,
        )
    )
