"""Fit and audit affine controllers on a named local relative-motion reference archive."""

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
from kedalion.sim import relative_motion_affine_reference as independent
from kedalion.sim import relative_motion_benchmark as bench
from kedalion.sim.relative_motion import score, teacher_increment
from kedalion.sim.replay_residual_setup import compile_study_model

FEATURES = {
    "paired": ["donor_now_rad", "receiver_now_rad", "donor_start_rad", "receiver_start_rad"],
    "structured": ["receiver_now_rad", "current_error_m", "zeros3", "zeros3"],
    "receiver": ["receiver_now_rad", "receiver_start_rad", "zeros3", "zeros3"],
}
POLICIES = (*FEATURES, "swapped_donor", "reversed_teacher")


def fit(rows):
    """Fit exclusively to training teacher states. Score withheld labels separately."""
    train = rows["train_mask"]
    target = rows["labels"][train].reshape(-1, 3)
    held = rows["labels"][~train]
    coefs, diagnostics = {}, {}
    for name in FEATURES:
        x = rows[name][train].reshape(-1, 12)
        design = np.column_stack((np.ones(len(x)), x))
        coef, _, rank, _ = np.linalg.lstsq(design, target, rcond=None)
        coefs[name] = coef
        held_x = rows[name][~train]
        prediction = np.concatenate((np.ones_like(held_x[:, :, :1]), held_x), axis=2) @ coef
        diagnostics[name] = {
            "train_rows": len(x),
            "rank": int(rank),
            "heldout_rows": held.shape[0] * held.shape[1],
            "axis_increment_mae_rad": abs(held - prediction).mean(axis=(0, 1)).tolist(),
        }
    return coefs, diagnostics


def policy_callback(plant, coefs, name):
    def predict(obs):
        if name == "reversed_teacher":
            return np.stack(
                [
                    -teacher_increment(plant.geometry(s[:3], s[3:6])[2], feature[3:6])
                    for s, feature in zip(obs["paired"], obs["structured"], strict=True)
                ]
            )
        key = "paired" if name == "swapped_donor" else name
        x = obs[key].copy()
        if name == "swapped_donor":
            x[:, :3] = x[:, :3].reshape(-1, 2, 3)[:, ::-1].reshape(-1, 3)
        return np.column_stack([np.ones(len(x)), x]) @ coefs[key]

    return predict


def _arrays(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as a:
        if len(set(a.files)) != len(a.files):
            raise ValueError("duplicate archive field")
        return {k: a[k] for k in a.files}


def _require_source(source, seal):
    if sha256_hex(_read(source / "SHA256SUMS")) != seal:
        raise ValueError("source SHA256SUMS differs from requested identity")


def _bound_source(source, seal, root):
    _require_source(source, seal)
    verified = bench.verify(source, root)
    source_sums = _read(source / "SHA256SUMS")
    if sha256_hex(source_sums) != seal:
        raise ValueError("source changed during verification")
    listing = {
        name: digest
        for digest, name in (row.split("  ", 1) for row in source_sums.decode().splitlines())
    }
    meta = canonical_json_line(verified["report"])
    data = _read(source / "source.npz")
    if sha256_hex(meta) != listing["report.json"] or sha256_hex(data) != listing["source.npz"]:
        raise ValueError("source inputs differ from the pinned reference")
    identity = {
        "sha256sums_sha256": seal,
        "source_npz_sha256": listing["source.npz"],
        "report_sha256": listing["report.json"],
        "schema_id": verified["report"]["schema_id"],
    }
    return verified, identity, _arrays(data)


def _prepare(source, seal, root):
    parent, identity, rows = _bound_source(source, seal, root)
    info = parent["report"]
    coefs, diagnostics = fit(rows)
    report = {
        "schema_id": "kedalion.relative-motion-affine.v1",
        "scope": "SIMULATION_ONLY_COMPARISON",
        "profile": info["profile"],
        "parent": identity,
        "protocol_sha256": info["protocol_sha256"],
        "train_groups": info["train_groups"],
        "held_out_groups": info["held_out_groups"],
        "model_inputs": info["model_inputs"],
        "feature_order": FEATURES,
        "coefficient_first_row": "intercept",
        "eligibility": (
            "Three proximal model joints, known synthetic state and relative "
            "gripperframe error in free space."
        ),
        "open_loop": diagnostics,
        "closed_loop": {},
        "source_sha256": {
            p.name: sha256_hex(_read(p)) for p in (Path(__file__), Path(independent.__file__))
        },
    }
    return report, rows, coefs, parent["independent_transitions"]


def _cases(plant, coefs, held):
    for name in POLICIES:
        for tag, response in bench.RESPONSES.items():
            policy = policy_callback(plant, coefs, name)
            trace = plant.rollout(held, policy, response=response, ticks=32, seed_base=61200)
            yield f"{name}-{tag}", name, response, trace


def _separate(source, destination):
    source, destination = _path(source), _path(destination)
    if source.is_relative_to(destination) or destination.is_relative_to(source):
        raise ValueError("source and comparison directories must be disjoint")
    return source, destination


def compare(source, seal, out, root=Path(".")):
    source, out = _separate(source, out)
    if out.exists():
        raise FileExistsError(out)
    report, _, coefs, _ = _prepare(source, seal, root)
    plant, _, _ = bench._models(root)
    with TemporaryDirectory(prefix=".relative-affine-", dir=out.parent) as scratch:
        stage = Path(scratch) / "publish"
        stage.mkdir(mode=0o700)
        np.savez_compressed(stage / "coefficients.npz", **coefs)
        for label, _, _, trace in _cases(plant, coefs, report["held_out_groups"]):
            np.savez_compressed(stage / f"{label}.npz", **trace)
            report["closed_loop"][label] = score(trace)
        (stage / "report.json").write_bytes(canonical_json_line(report))
        write_manifest(stage)
        write_sha256sums(stage)
        _require_source(source, seal)
        if verify_bundle(source):
            raise ValueError("source archive changed during comparison")
        _publish(stage, out)
    return report


def _read_arrays(run, name, expected, members):
    raw = _read(run / name)
    if sha256_hex(raw) != members.get(name):
        raise ValueError(f"comparison member differs: {name}")
    stored = _arrays(raw)
    if stored.keys() != expected.keys():
        raise ValueError(f"{name}: wrong fields")
    for field, value in expected.items():
        observed = stored[field]
        if (
            observed.shape != value.shape
            or observed.dtype != value.dtype
            or observed.tobytes() != value.tobytes()
        ):
            raise ValueError(f"{name}: regenerated {field} differs")
    return stored


def verify(source, seal, run, root=Path(".")):
    source, run = _separate(source, run)
    if verify_bundle(run):
        raise ValueError("comparison manifest differs")
    manifest = _read(run / "manifest.json")
    members = strict_json_loads(manifest)["files"]
    expected = {
        "report.json",
        "coefficients.npz",
        *(f"{p}-{tag}.npz" for p in POLICIES for tag in bench.RESPONSES),
    }
    if set(members) != expected:
        raise ValueError("incomplete or unexpected comparison payload")

    report, rows, coefs, parent_steps = _prepare(source, seal, root)
    saved = _read(run / "report.json")
    if (
        sha256_hex(saved) != members["report.json"]
        or strict_json_loads(saved)["parent"] != report["parent"]
    ):
        raise ValueError("comparison bound to a different source")
    stored = _read_arrays(run, "coefficients.npz", coefs, members)
    alt = independent.refit(rows, report["train_groups"], stored, report["open_loop"])
    plant, settings, _ = bench._models(root)
    single, _ = compile_study_model(root / settings.xml, settings)
    reference = independent.AffineReplay(single)
    held = report["held_out_groups"]
    steps = 0
    for label, policy, response, trace in _cases(plant, coefs, held):
        tr = _read_arrays(run, f"{label}.npz", trace, members)
        norms = reference.check_affine(tr, held, policy, response, alt)
        result = score(tr)
        if not np.isclose(norms.mean(), result["next_mean_mm"], rtol=1e-12, atol=2e-12):
            raise ValueError(f"independent held-out error differs for {label}")
        report["closed_loop"][label] = result
        steps += norms.size
    if saved != canonical_json_line(report):
        raise ValueError("comparison report differs from trajectory replay")
    _require_source(source, seal)
    if manifest != _read(run / "manifest.json") or verify_bundle(run) or verify_bundle(source):
        raise ValueError("archive changed during comparison replay")
    return {
        "report": report,
        "independent_parent_transitions": parent_steps,
        "independent_affine_transitions": steps,
        "independent_fits": len(alt),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("compare", "verify"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--source", type=Path, required=True)
        cmd.add_argument("--source-sha256", required=True)
        cmd.add_argument("--out" if name == "compare" else "--run", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = (
            compare(args.source, args.source_sha256, args.out)
            if args.command == "compare"
            else verify(args.source, args.source_sha256, args.run)
        )
        print(canonical_json_line(result).decode().rstrip())
    except (ValueError, KeyError, OSError, TypeError, BadZipFile, EOFError) as exc:
        print(f"Relative-motion affine comparison refused: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
