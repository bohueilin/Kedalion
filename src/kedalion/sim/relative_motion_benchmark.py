"""Generate or independently verify the local paired relative-motion reference benchmark."""

from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

import numpy as np

from kedalion.bringup.training_view import _path, _publish, _read
from kedalion.evidence.bundle import verify_bundle, write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads
from kedalion.sim import bimanual_alignment, model, relative_motion, relative_motion_reference
from kedalion.sim.hygiene import ModelSettings
from kedalion.sim.relative_motion import RelativeMotionPlant, score
from kedalion.sim.relative_motion_reference import SingleArmReference
from kedalion.sim.replay_residual_setup import compile_study_model

PROTOCOL = Path("docs/protocols/relative-motion-study-v1.json")
PROTOCOL_SHA = "2b3a6c1d89bd8e9e940b452e5899e4f99eb2e2cbf5339cf9cea8c9d5b3f51136"
RESPONSES = {"instant": 1.0, "half": 0.5}
POLICIES = ("teacher", "hold")


def split(profile):
    if profile == "small":
        return [0], [96]
    if profile == "full":
        return list(range(96)), list(range(96, 128))
    raise ValueError("expected small or full benchmark profile")


def _models(root):
    if sha256_hex(_read(root / PROTOCOL)) != PROTOCOL_SHA:
        raise ValueError("benchmark protocol differs from its prospective source")
    settings = ModelSettings.from_yaml(root / "configs/sim/cage.yaml")
    xml = root / settings.xml
    plant, pins = compile_study_model(xml, settings, loader=RelativeMotionPlant.from_xml)
    return plant, settings, pins


def _cases(train, held):
    yield "source", [*train, *held], "teacher", 1.0
    for policy in POLICIES:
        for name, response in RESPONSES.items():
            yield f"{policy}-{name}", held, policy, response


def _trace(plant, train, name, ids, policy, response):
    tr = plant.rollout(ids, policy, response=response, ticks=32, seed_base=61200)
    if name == "source":
        tr["train_mask"] = np.isin(tr["group"], train)
    return tr


def _report(profile, train, held, pins):
    code = [
        Path(__file__),
        *(
            Path(m.__file__)
            for m in (bimanual_alignment, model, relative_motion, relative_motion_reference)
        ),
    ]
    return {
        "schema_id": "kedalion.relative-motion-reference.v1",
        "scope": "SIMULATION_ONLY_REFERENCE",
        "profile": profile,
        "train_groups": train,
        "held_out_groups": held,
        "teacher_source_transitions": 2 * (len(train) + len(held)) * 32,
        "ticks_per_episode": 32,
        "seed_base": 61200,
        "baseline_eligibility": "Hold and teacher controls on model joint coordinates only.",
        "placement": {"right_base_translation_m": [0.0, -0.4, 0.0], "right_base_yaw_rad": 0.0},
        "protocol_sha256": PROTOCOL_SHA,
        "model_inputs": pins,
        "numpy_version": np.__version__,
        "source_sha256": {p.name: model.file_sha256(p) for p in code},
        "controls": {},
    }


def generate(profile, out, root=Path(".")):
    train, held = split(profile)
    out = _path(out)
    if out.exists():
        raise FileExistsError(out)
    plant, _, pins = _models(root)
    report = _report(profile, train, held, pins)
    with TemporaryDirectory(prefix=".relative-motion-", dir=out.parent) as scratch:
        stage = Path(scratch) / "publish"
        stage.mkdir(mode=0o700)
        for name, ids, policy, response in _cases(train, held):
            tr = _trace(plant, train, name, ids, policy, response)
            np.savez_compressed(stage / f"{name}.npz", **tr)
            if name != "source":
                report["controls"][name] = score(tr)
        (stage / "report.json").write_bytes(canonical_json_line(report))
        write_manifest(stage)
        write_sha256sums(stage)
        _publish(stage, out)
    return report


def verify(run, root=Path(".")):
    run = _path(run)
    problems = verify_bundle(run)
    if problems:
        raise ValueError(f"benchmark manifest differs: {problems[0]}")
    manifest = _read(run / "manifest.json")
    members = strict_json_loads(manifest)["files"]

    def read(name):
        raw = _read(run / name)
        if sha256_hex(raw) != members.get(name):
            raise ValueError(f"benchmark member changed: {name}")
        return raw

    saved = read("report.json")
    profile = strict_json_loads(saved)["profile"]
    train, held = split(profile)
    plant, settings, pins = _models(root)
    single, _ = compile_study_model(root / settings.xml, settings)
    reference = SingleArmReference(single)
    report = _report(profile, train, held, pins)
    cases = list(_cases(train, held))
    if set(members) != {"report.json", *(f"{name}.npz" for name, *_ in cases)}:
        raise ValueError("expected exactly the complete named benchmark payload")
    steps = 0
    for name, ids, policy, response in cases:
        expected = _trace(plant, train, name, ids, policy, response)
        with np.load(io.BytesIO(read(f"{name}.npz")), allow_pickle=False) as archive:
            if len(archive.files) != len(expected) or set(archive.files) != set(expected):
                raise ValueError(f"{name}: transition fields differ")
            tr = {}
            for key, a in expected.items():
                b = archive[key]
                if a.shape != b.shape or a.dtype != b.dtype or a.tobytes() != b.tobytes():
                    raise ValueError(f"{name}: regenerated {key} differs")
                tr[key] = b
        steps += reference.check(tr, ids, policy, response)
        if name != "source":
            report["controls"][name] = score(tr)
    if saved != canonical_json_line(report):
        raise ValueError("benchmark report differs from replay")
    if manifest != _read(run / "manifest.json") or verify_bundle(run):
        raise ValueError("benchmark archive changed during replay")
    return {"report": report, "independent_transitions": steps}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("generate")
    make.add_argument("--profile", choices=["small", "full"], required=True)
    make.add_argument("--out", type=Path, required=True)
    check = commands.add_parser("verify")
    check.add_argument("--run", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = (
            generate(args.profile, args.out) if args.command == "generate" else verify(args.run)
        )
        print(canonical_json_line(result).decode().rstrip())
    except (ValueError, KeyError, OSError, TypeError, BadZipFile, EOFError) as exc:
        print(f"Relative-motion benchmark refused: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
