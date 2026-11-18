"""D-V prepares its model from the two sealed fixture maps and recorded calibration."""

import json
import shutil
from pathlib import Path

import mujoco
import pytest

from kedalion.bringup.joint_map import record_map
from kedalion.evidence.canonical import canonical_digest, canonical_json_line, sha256_hex
from kedalion.sim.engine import engine_record
from tests.sim.test_joint_map_identification import planted as planted
from tests.unit.bringup.test_joint_map_capture import owner_input
from tests.unit.bringup.test_joint_map_capture import root as root

MODEL_DIR = Path("third_party/menagerie/robotstudio_so101")


def digest(path):
    return sha256_hex(path.read_bytes())


@pytest.fixture
def calibrated(root):
    # Session metadata uses canonical JSON SHA-256, not the newline-framed file's SHA.
    entries = {
        f"kd_{role}_{side}": (
            digest(root / f"calibration/kd_follower_{side}.json")
            if role == "follower"
            else "a" * 64
        )
        for role in ("follower", "leader")
        for side in ("left", "right")
    }
    (root / "calibration/manifest.json").write_bytes(canonical_json_line(entries))
    return entries


@pytest.fixture
def identified(root, calibrated, planted):
    _, _, unit, poses = planted
    for side in ("left", "right"):
        owner = owner_input(unit, poses) | {"unit": f"follower_{side}"}
        record, _, _ = record_map(
            root,
            f"follower_{side}",
            owner,
            [p["q"] for p in poses],
            root / f"evidence-{side}",
            f"map-{side}",
            "Supervisor",
        )
        assert record.outcome == "PASS"
    return {canonical_digest(calibrated)}


def test_binds_pinned_model_two_pass_records_and_canonical_calibration(root, identified):
    from kedalion.sim.replay_residual_setup import prepare_model

    model, units, meta = prepare_model(root, identified)
    assert model.nq == model.nu == 6
    assert all(units[side].status == "identified" for side in ("left", "right"))
    assert meta["engine"] == engine_record()
    assert meta["calibration_manifest_digest"] in identified
    assert meta["calibration_manifest_sha256"] == digest(root / "calibration/manifest.json")
    assert meta["joint_mapping_sha256"] == digest(root / "configs/sim/joint_mapping.yaml")
    assert meta["model_files_sha256sums_digest"] == digest(root / MODEL_DIR / "SHA256SUMS")
    assert meta["xml_sha256"] == digest(root / MODEL_DIR / "so101.xml")
    assert meta["timestep_s"] == model.opt.timestep
    for side in ("left", "right"):
        assert meta["units"][side] == {
            "report_sha256": digest(root / f"evidence-{side}/joint_map.json"),
            "evidence_sha256sums_digest": digest(root / f"evidence-{side}/SHA256SUMS"),
            "exit_record_sha256": digest(root / f"exit/block1-17-joint-map-{side}.json"),
            "calibration_sha256": digest(root / f"calibration/kd_follower_{side}.json"),
        }
    assert str(root) not in json.dumps(meta)
    assert "fixture-serial" not in json.dumps(meta)


def test_identity_maps_refuse_without_physical_record(root, calibrated):
    from kedalion.sim.replay_residual_setup import prepare_model

    with pytest.raises(ValueError, match="PASS"):
        prepare_model(root, {canonical_digest(calibrated)})


@pytest.mark.parametrize(
    "problem",
    [
        "missing",
        "wrong_hash",
        "mixed_sessions",
        "wrong_follower",
        "bad_schema",
        "tampered_calibration",
        "wrong_exit",
        "edited_report",
    ],
)
def test_refuses_unbound_calibration_or_joint_map(root, calibrated, identified, problem):
    from kedalion.sim.replay_residual_setup import prepare_model

    matched = identified
    reason = "calibration"
    if problem == "missing":
        matched = set()
    elif problem == "wrong_hash":
        matched = {"0" * 64}
    elif problem == "mixed_sessions":
        matched = identified | {"0" * 64}
    elif problem in ("wrong_follower", "bad_schema"):
        edited = calibrated | {"kd_follower_right": "0" * 64}
        if problem == "bad_schema":
            edited.pop("kd_leader_right")
        (root / "calibration/manifest.json").write_bytes(canonical_json_line(edited))
        matched = {canonical_digest(edited)}
    elif problem == "tampered_calibration":
        (root / "calibration/kd_follower_right.json").write_text("{}")
    elif problem == "wrong_exit":
        left = root / "exit/block1-17-joint-map-left.json"
        (root / "exit/block1-17-joint-map-right.json").write_bytes(left.read_bytes())
        reason = "joint-map"
    elif problem == "edited_report":
        (root / "evidence-right/joint_map.json").write_text("{}")
        reason = "joint-map"
    with pytest.raises(ValueError, match=reason):
        prepare_model(root, matched)


@pytest.mark.parametrize(
    "damage", ["asset", "relisted_asset", "pinned_xml", "model_commit", "wrapper", "engine"]
)
def test_refuses_model_pin_or_asset_drift(root, identified, monkeypatch, damage):
    from kedalion.sim.replay_residual_setup import prepare_model

    if damage in ("asset", "relisted_asset"):
        # The fixture starts with a symlink to the read-only vendored files. Replace
        # that *link* with a complete private copy before changing a single byte.
        original = (root / "third_party").resolve()
        (root / "third_party").unlink()
        shutil.copytree(original, root / "third_party")
        mesh = root / MODEL_DIR / "assets/base_so101_v2.stl"
        before = digest(mesh)
        mesh.write_bytes(mesh.read_bytes() + b"changed")
        if damage == "relisted_asset":
            sums = root / MODEL_DIR / "SHA256SUMS"
            sums.write_text(sums.read_text().replace(before, digest(mesh)))
    elif damage in ("pinned_xml", "model_commit"):
        config = root / "configs/sim/cage.yaml"
        key = "xml_sha256" if damage == "pinned_xml" else "menagerie_commit"
        config.write_text(config.read_text().replace(f"  {key}: ", f"  {key}: a"))
    elif damage == "wrapper":
        monkeypatch.setattr(mujoco, "__version__", "other")
    else:
        monkeypatch.setattr(mujoco, "mj_versionString", lambda: "other")
    with pytest.raises(ValueError, match="asset|pin|model of record"):
        prepare_model(root, identified)
