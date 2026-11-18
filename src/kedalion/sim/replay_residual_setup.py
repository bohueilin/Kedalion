"""Verify the Table 9 model, unit map evidence and recorded calibration before replay."""

from __future__ import annotations

import re
from pathlib import Path
from tempfile import TemporaryDirectory

from kedalion.bringup.calibration import arm_ids
from kedalion.bringup.joint_map import MAPPING, MODEL, criterion, require_identified_unit
from kedalion.bringup.rig import RigConfig
from kedalion.evidence.canonical import canonical_digest, sha256_hex, strict_json_loads
from kedalion.sim.engine import engine_record
from kedalion.sim.hygiene import ModelSettings
from kedalion.sim.model import TIMESTEP_S, file_sha256, load_arm, load_unit_maps

# ADR-0005 pins both the bindings and native runtime through step 44. Table 9 pins the
# model commit. The digest below is the committed GNU manifest for that exact tree.
_ENGINE_PIN = "3.17.0"
_MODEL_COMMIT = "3abca2e302625cec9429c49806121ea2855cef81"
_MODEL_SUMS = "30fe8a03c15c5fe6096d7e4ae0eeac32d4e24d0de5032db1a0e85e1342320bc4"
_XML = Path("third_party/menagerie/robotstudio_so101/so101.xml")


def compile_pinned_model(xml_path, settings, loader=load_arm):
    """Compile from a private copy of the model-of-record bytes, including its meshes."""
    if settings.xml != _XML.as_posix() or settings.menagerie_commit != _MODEL_COMMIT:
        raise ValueError("expected the Table 9 model of record")
    directory = xml_path.parent
    sums = (directory / "SHA256SUMS").read_bytes()
    if sha256_hex(sums) != _MODEL_SUMS:
        raise ValueError("model asset manifest differs from the Table 9 pin")
    # Compile only these verified bytes. A mutable archive may change after a read;
    # hashing the meshes and then loading from the original paths would race that edit.
    with TemporaryDirectory(prefix="replay-model-") as name:
        snapshot = Path(name)
        for line in sums.decode("ascii").splitlines():
            expected, filename = line.split("  ", 1)
            data = (directory / filename).read_bytes()
            if sha256_hex(data) != expected:
                raise ValueError(f"model asset {filename} differs from the Table 9 pin")
            if filename == xml_path.name and settings.xml_sha256 != expected:
                raise ValueError("configured model XML digest differs from the Table 9 pin")
            if filename == xml_path.name or filename.startswith("assets/"):
                target = snapshot / filename
                target.parent.mkdir(exist_ok=True)
                target.write_bytes(data)
        return loader(snapshot / xml_path.name)


def pinned_engine_record():
    """ADR-0005 pins the loaded Python bindings and native runtime independently."""
    engine = engine_record()
    if engine["mujoco_version"] != _ENGINE_PIN or engine["mj_version_string"] != _ENGINE_PIN:
        raise ValueError("ADR-0005 requires the engine pin for both bindings and runtime")
    return engine


def compile_study_model(xml, settings, loader=load_arm):
    """Return the compiled model and the Table 9 inputs verified for its private snapshot."""
    engine = pinned_engine_record()
    model = compile_pinned_model(xml, settings, loader)
    return model, {
        "engine": engine,
        "menagerie_commit": _MODEL_COMMIT,
        "xml_sha256": settings.xml_sha256,
        "model_files_sha256sums_digest": _MODEL_SUMS,
    }


def _calibration(root, expected_hashes):
    raw = (root / "calibration/manifest.json").read_bytes()
    manifest = strict_json_loads(raw)
    rig = RigConfig.from_yaml(root / "configs/robots/rig.yaml", allow_tbd=True)
    ids = arm_ids(rig)
    all_ids = {arm_id for _, arm_id in ids.values()}
    if (
        len(all_ids) != len(ids)
        or any(Path(arm_id).name != arm_id for arm_id in all_ids)
        or not isinstance(manifest, dict)
        or set(manifest) != all_ids
        or any(
            value is not None
            and not (isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value))
            for value in manifest.values()
        )
    ):
        raise ValueError("invalid four-arm calibration manifest")
    digest = canonical_digest(manifest)
    if expected_hashes != {digest}:
        raise ValueError("declared sessions must share this canonical calibration manifest digest")
    followers = {}
    for side in ("left", "right"):
        arm_id = ids["follower_" + side][1]
        actual = file_sha256(root / "calibration" / f"{arm_id}.json")
        if actual != manifest[arm_id]:
            raise ValueError(f"calibration mirror for {side} differs from session manifest")
        followers[side] = actual
    return followers, digest, sha256_hex(raw)


def _map_proof(root, side, unit, calibration_sha):
    expected_exit = f"exit/{criterion(side)}.json"
    if unit.status != "identified" or unit.evidence != expected_exit or not unit.evidence_dir:
        raise ValueError(
            f"joint-map {side} requires a matching PASS exit record and sealed observations"
        )
    evidence = root / unit.evidence_dir
    files = {
        "exit_record_sha256": root / expected_exit,
        "report_sha256": evidence / "joint_map.json",
        "evidence_sha256sums_digest": evidence / "SHA256SUMS",
    }
    hashes = {key: file_sha256(path) for key, path in files.items()}
    require_identified_unit(root, side, unit)
    report = (evidence / "joint_map.json").read_bytes()
    if (
        sha256_hex(report) != hashes["report_sha256"]
        or strict_json_loads(report)["binding"]["calibration_sha256"] != calibration_sha
        or any(file_sha256(path) != hashes[key] for key, path in files.items())
    ):
        raise ValueError(f"joint-map {side} evidence changed during verification")
    return hashes | {"calibration_sha256": calibration_sha}


def prepare_model(root: Path, calibration_hashes: set[str]):
    """Bind both maps to their PASS records, and the same calibration to every session.

    Returns the locked single-arm model reused by both independent trajectories, the
    two unit maps and portable provenance. Raw calibrations, adapter serials and the
    owner's evidence locations stay in the local source archives.
    """
    root = Path(root)
    engine = pinned_engine_record()
    map_sha = file_sha256(root / MAPPING)
    config_sha = file_sha256(root / MODEL)
    settings = ModelSettings.from_yaml(root / MODEL)
    if settings.xml != _XML.as_posix() or settings.menagerie_commit != _MODEL_COMMIT:
        raise ValueError("D-V requires the Table 9 model of record")
    units = load_unit_maps(root / MAPPING)
    if set(units) != {"left", "right"}:
        raise ValueError("expected a map for each of the two followers")
    cal, manifest_digest, manifest_file_sha = _calibration(root, calibration_hashes)
    proofs = {side: _map_proof(root, side, units[side], cal[side]) for side in ("left", "right")}
    model = compile_pinned_model(root / _XML, settings)
    if file_sha256(root / MAPPING) != map_sha or file_sha256(root / MODEL) != config_sha:
        raise ValueError("model or joint mapping configuration changed during verification")
    return (
        model,
        units,
        {
            "engine": engine,
            "menagerie_commit": _MODEL_COMMIT,
            "xml_sha256": settings.xml_sha256,
            "model_files_sha256sums_digest": _MODEL_SUMS,
            "sim_config_sha256": config_sha,
            "joint_mapping_sha256": map_sha,
            "calibration_manifest_digest": manifest_digest,
            "calibration_manifest_sha256": manifest_file_sha,
            "units": proofs,
            "timestep_s": TIMESTEP_S,
        },
    )
