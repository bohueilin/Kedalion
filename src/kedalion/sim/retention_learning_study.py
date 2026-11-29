"""Grouped, training-only response classification and an independent exact-packet error bound."""

import argparse
import json
import math
import shutil
import subprocess
import sys
from collections import defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from kedalion.bringup.training_view import _publish
from kedalion.evidence.bundle import verify_bundle, write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_line
from kedalion.sim import retention_classifier as clf
from kedalion.sim import retention_observer as wire
from kedalion.sim.retention_response import LOADS, TURNS, WORLDS
from kedalion.sim.retention_response_study import check_schedule

DESIGN = Path("docs/protocols/retention-learning-study.json")
PIN = "65b6e4753274a411b0078830d58eb96ed7585219caa8b84f4c2c6bfc78b805c4"
EXPOSURES = ("nuisance_withheld", "nuisance_exposed")
REPS = ("passive_height", "passive_height_reaction", "active_travel", "active_travel_reaction")
NAMES = ("majority", "forced", "strict_nearest", "exact_support")
PROGRAMS = tuple(product(TURNS, LOADS))


def _sha(data):
    return sha256(data).hexdigest()


def read_protocol(path):
    data = path.read_bytes()
    protocol = json.loads(data)
    shipped = _sha(data)
    scientific = _sha(canonical_json_line({k: v for k, v in protocol.items() if k != "scope"}))
    # One sentence describing external validity was edited for public-text policy.
    # The retained prospective copy has identical enrollment, splits, inputs and scoring.
    if (
        shipped != "ef727aa08c68f1ec24f50f7767777d0496a90dab34b84f7392a1b879fb179f9c"
        or scientific != "889eda5e50214c8622b901c5c803137d0382bacc418694e529e2b440292ea676"
    ):
        raise ValueError("learner protocol differs")
    return protocol, {
        "protocol": PIN,
        "packaged_protocol": shipped,
        "scientific_fields_sha256": scientific,
    }


def _rows(path):
    return [json.loads(b) for b in path.read_bytes().splitlines()]


def _write_rows(path, items):
    with path.open("xb") as f:
        for row in items:
            f.write(canonical_json_line(row))


def public_features(rows, signals):
    check_schedule(rows)
    groups = defaultdict(dict)
    cache = {}
    for r in rows:
        h = r["signal"]
        if h not in cache:
            p = Path(signals) / (h + ".npz")
            if _sha(p.read_bytes()) != h:
                raise ValueError("observed packet digest differs")
            with np.load(p, allow_pickle=False) as a:
                if len(a.files) != len(set(a.files)):
                    raise ValueError("duplicate sensor channel")
                v = {k: a[k] for k in a.files}
            raw = wire.readout(v, "complete")
            cache[h] = (v, raw)
        _, read = cache[h]
        if not (
            read["clock_present"]
            and read["load"] == r["applied_load"]
            and math.isclose(read["start_deg"], r["initial_deg"], abs_tol=1e-12)
            and math.isclose(read["turn_deg"], r["turn"], abs_tol=1e-12)
        ):
            raise ValueError("packet comes from a different observed program")
        groups[r["block"]][r["turn"], r["load"]] = r
    cases = []
    bank = defaultdict(list)
    for case, program in sorted(groups.items()):
        ordered = [program[k] for k in PROGRAMS]
        hashes = [r["signal"] for r in ordered]
        passive = cache[program[0, 0]["signal"]][0]
        heights = passive["ruler_px"][:200]
        react = passive["reaction"][:200]
        bank["passive_height"].append(heights)
        bank["passive_height_reaction"].append(np.r_[heights, react])
        travel = []
        all_active = []
        for h in hashes:
            v, read = cache[h]
            distance = int(v["ruler_px"][-1] - v["ruler_px"][399])
            travel.append(distance)
            all_active.extend(
                [distance, read["signed_reaction_impulse"], read["peak_abs_reaction"]]
            )
        bank["active_travel"].append(travel)
        bank["active_travel_reaction"].append(all_active)
        cases.append(
            dict(
                case=case,
                trials=[r["trial"] for r in ordered],
                signals=hashes,
                signature=_sha(canonical_json_line(hashes)),
            )
        )
    return cases, {k: np.asarray(v, dtype=float) for k, v in bank.items()}


def _geometry(start, gap):
    return f"angle{start}-clearance{gap}"


def _labeled_cases(source, blind):
    truth = _rows(source / "truth_index.jsonl")
    by_id = {r["trial"]: r for r in truth}
    out = []
    if len(by_id) != 540 or len(blind) != 60:
        raise ValueError("source case inventory differs")
    for row in blind:
        joined = [by_id[k] for k in row["trials"]]
        settings = {(r["block"], r["start"], r["gap"], r["mass"], r["world"]) for r in joined}
        if len(settings) != 1 or [r["signal"] for r in joined] != row["signals"]:
            raise ValueError("response truth labels cross source cases or observations")
        case, start, gap, mass, world = settings.pop()
        if case != row["case"] or world not in WORLDS:
            raise ValueError("source subject identity differs")
        out.append(
            dict(
                **row,
                geometry=_geometry(start, gap),
                mass=mass,
                mechanism=world,
                truth=int(world == "keeper"),
            )
        )
    if len({(r["geometry"], r["mass"], r["mechanism"]) for r in out}) != len(out):
        raise ValueError("duplicate case in held-out geometry roster")
    return out


def score_policy(rows, choices):
    if len(rows) != len(choices):
        raise ValueError("decision count differs")

    def output(pairs):
        return clf.metrics([r["truth"] for r, p in pairs], [p for r, p in pairs])

    data = list(zip(rows, choices, strict=True))
    by = {name: output([(r, p) for r, p in data if r["mechanism"] == name]) for name in WORLDS}
    return {**output(data), "per_class": by}


def _fit(cases, bank):
    fits = []
    predictions = []
    folds = sorted({r["geometry"] for r in cases})
    if len(folds) != 6:
        raise ValueError("expected six independent initial-geometry folds")
    for exposure, fold, rep in product(EXPOSURES, folds, REPS):
        train = [
            i
            for i, r in enumerate(cases)
            if r["geometry"] != fold
            and (exposure == "nuisance_exposed" or r["mechanism"] != "coindexed_obstacle")
        ]
        held = [i for i, r in enumerate(cases) if r["geometry"] == fold]
        if len(train) != (40 if exposure == "nuisance_withheld" else 50) or len(held) != 10:
            raise ValueError("wrong training or test cohort")

        def blind(indices, vectors):
            return [
                {
                    "case": cases[i]["case"],
                    "geometry": cases[i]["geometry"],
                    "signature": cases[i]["signature"],
                    "x": vectors[i],
                }
                for i in indices
            ]

        train_labels = {cases[i]["case"]: cases[i]["truth"] for i in train}
        result = clf.fit_predict(blind(train, bank[rep]), blind(held, bank[rep]), train_labels)
        base = dict(fold=fold, exposure=exposure, representation=rep)
        fits.append(
            base
            | {k: v for k, v in result.items() if k != "rows"}
            | {"training_labels": train_labels}
        )
        for scored, i in zip(result["rows"], held, strict=True):
            case = cases[i]
            predictions.append(
                base | scored | {k: case[k] for k in ("signature", "truth", "mechanism")}
            )
    return fits, predictions


def _assess(cases, pred):
    outcomes = {}
    curves = []
    bounds = {}
    inputs = [r | {"fold": r["geometry"]} for r in cases]
    for population in ("all", "without_nuisance"):
        retained = {
            r["case"]
            for r in cases
            if population == "all" or r["mechanism"] != "coindexed_obstacle"
        }
        bound = clf.equivalence_bound([r for r in inputs if r["case"] in retained])
        n = bound["cases"]
        bound["maximum_forced_accuracy"] = (n - bound["mandatory_errors_full_coverage"]) / n
        bound["maximum_zero_error_oracle_coverage"] = bound["pure_cases"] / n
        bounds[population] = bound
        for exposure, rep in product(EXPOSURES, REPS):
            key = f"{population}/{exposure}/{rep}"
            rows = [
                r
                for r in pred
                if r["case"] in retained and (r["exposure"], r["representation"]) == (exposure, rep)
            ]
            if len(rows) != len(retained) or len({r["case"] for r in rows}) != len(rows):
                raise ValueError("incomplete out-of-fold predictions")
            outcomes[key] = {name: score_policy(rows, [r[name] for r in rows]) for name in NAMES}
            for m in clf.margin_curve(rows):
                threshold = m["margin_threshold"]
                selected = [
                    r["forced"] if threshold is not None and r["margin"] >= threshold else None
                    for r in rows
                ]
                curves.append(
                    dict(
                        population=population,
                        exposure=exposure,
                        representation=rep,
                        **m,
                        per_class=score_policy(rows, selected)["per_class"],
                    )
                )
    return outcomes, curves, bounds


def generate(source, out):
    source, out = Path(source), Path(out)
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    protocol, bindings = read_protocol(DESIGN)
    pins = protocol["source"]
    if (
        _sha((source / "report.json").read_bytes()) != pins["report"]
        or _sha((source / "manifest.json").read_bytes()) != pins["manifest"]
        or verify_bundle(source)
    ):
        raise ValueError("parent retention source or member digests differ")
    with TemporaryDirectory(dir=out.parent) as n:
        temp = Path(n)
        stage = temp / "result"
        stage.mkdir()
        # The extractor receives the public schedule and anonymous sensor packets.
        public = temp / "public"
        public.mkdir()
        shutil.copyfile(source / "public_schedule.jsonl", public / "public_schedule.jsonl")
        shutil.copytree(source / "signals", public / "signals")
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "kedalion.sim.retention_learning_study",
                "extract",
                "--public",
                str(public),
                "--out",
                str(stage),
            ],
            cwd=public,
            check=True,
            capture_output=True,
        )
        cases = _labeled_cases(source, _rows(stage / "blind_cases.jsonl"))
        with np.load(stage / "features.npz", allow_pickle=False) as archive:
            bank = {k: archive[k] for k in archive.files}
        fits, pred = _fit(cases, bank)
        scores, curves, bounds = _assess(cases, pred)
        for f, v in (
            ("cases.jsonl", cases),
            ("fits.jsonl", fits),
            ("predictions.jsonl", pred),
            ("risk_coverage.jsonl", curves),
        ):
            _write_rows(stage / f, v)
        (stage / "ambiguity.json").write_bytes(canonical_json_line(bounds))
        report = dict(
            scope="SECONDARY_SIMULATION_ONLY_MECHANISM_RESPONSE_CLASSIFICATION",
            **bindings,
            parent=pins,
            cases=len(cases),
            native_trials=540,
            geometry_folds=6,
            fits=len(fits),
            out_of_fold_predictions=len(pred),
            risk_coverage_rows=len(curves),
            outcomes=scores,
            bounds={pop: {k: v for k, v in b.items() if k != "atoms"} for pop, b in bounds.items()},
            software={
                p.name: _sha(p.read_bytes())
                for p in (Path(__file__), Path(clf.__file__), Path(wire.__file__))
            },
            physical_labels_observed=0,
        )
        (stage / "report.json").write_bytes(canonical_json_line(report))
        write_manifest(stage)
        write_sha256sums(stage)
        _publish(stage, out)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    p = sub.add_parser("generate")
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("extract")
    p.add_argument("--public", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    if a.operation == "generate":
        report = generate(a.source, a.out)
        print(
            json.dumps(
                {
                    k: report[k]
                    for k in ("cases", "fits", "out_of_fold_predictions", "risk_coverage_rows")
                },
                sort_keys=True,
            )
        )
    else:
        cases, bank = public_features(
            _rows(a.public / "public_schedule.jsonl"), a.public / "signals"
        )
        _write_rows(a.out / "blind_cases.jsonl", cases)
        with (a.out / "features.npz").open("xb") as f:
            np.savez_compressed(f, **bank)
