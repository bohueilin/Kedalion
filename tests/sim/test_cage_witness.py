"""F-02 synthetic witnesses use actual sealed unit maps and explicit external frames."""

import csv
import json

import mujoco
import numpy as np
import pytest

from kedalion.evidence.canonical import canonical_digest, canonical_json_line, sha256_hex
from kedalion.sim.model import MOTORS, JointMapping, lerobot_to_model, load_unit_maps
from tests.sim.test_replay_residual_setup import calibrated as calibrated
from tests.sim.test_replay_residual_setup import identified as identified
from tests.sim.test_replay_residual_setup import planted as planted
from tests.sim.test_replay_residual_setup import root as root


def reference(path):
    return {"file": path.name, "sha256": sha256_hex(path.read_bytes())}


def write(directory, filename, payload):
    target = directory / filename
    target.write_bytes(canonical_json_line(payload))
    return reference(target)


def test_an_independent_landmark_exposes_a_shared_base_datum_error(
    root, identified, planted, capsys
):
    from kedalion.sim.cage_witness import main

    model, _, _, poses = planted
    survey = root / "survey"
    survey.mkdir()
    unit = load_unit_maps(root / "configs/sim/joint_mapping.yaml")["left"]
    data = mujoco.MjData(model)
    frame = {m + ".pos": float(i + 12) for i, m in enumerate(MOTORS)}
    data.qpos[:] = lerobot_to_model(frame, JointMapping.single(unit))
    mujoco.mj_forward(model, data)
    base = data.site("baseframe")
    to_base = base.xmat.reshape((3, 3)).T
    g = to_base @ (data.site("gripperframe").xpos - base.xpos)
    jaw = to_base @ (data.geom("moving_jaw_sph_tip1").xpos - base.xpos)
    # The observer and the map both reference a displaced physical base mark.
    # That same displacement cancels in a gripper observation relative to the mark.
    bias = np.array([0.012, -0.004, 0.008])
    physical_grip = g + bias
    csvfile = survey / "poses.csv"
    sample = poses[0]
    fields = list(frame) + ["x_m", "y_m", "z_m"]
    with csvfile.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerow(list(frame.values()) + (physical_grip - bias).tolist())
        writer.writerow([sample["q"][f] for f in frame] + sample["gripper_position_m"])
    rotation = np.array([[0.0, -1, 0], [1, 0, 0], [0, 0, 1]])
    translation = np.array([0.1, 0.2, 0.3])
    truth = jaw + bias
    frame_xyz = rotation.T @ (truth - translation)
    references = write(
        survey,
        "fiducials.json",
        {"method": "synthetic datum", "translation_m": translation.tolist()},
    )
    observed_xyz = write(survey, "jaw-probe.json", {"xyz_m": frame_xyz.tolist()})
    datum = write(
        survey,
        "datum.json",
        {
            "reference_source": references,
            "rotation_to_base": rotation.tolist(),
            "translation_to_base_m": translation.tolist(),
            "relationship_to_mapping_datum": "owner_declared_independent",
            "derivation": "Synthetic separate fiducials fixed before landmark generation",
        },
    )
    ref = write(
        survey,
        "witnesses.json",
        [
            {
                "row": 0,
                "keypoint": "moving_jaw_sph_tip1",
                "frame": "survey",
                "xyz_m": frame_xyz.tolist(),
                "observation_source": observed_xyz,
                "correspondence": "Synthetic center of the collision sphere",
            }
        ],
    )
    manifest = {
        "schema_id": "kedalion.cage-witness-input.v1",
        "source_kind": "SYNTHETIC",
        "calibration_manifest_digest": next(iter(identified)),
        "arms": {
            "left": {
                "poses": reference(csvfile),
                "step25_datum_relationship": "shared_with_mapping",
                "frames": {"survey": datum},
                "witnesses": ref,
            }
        },
    }
    write(survey, "input.json", manifest)
    assert main(["--root", str(root), "--study", str(survey / "input.json")]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["source_kind"] == "SYNTHETIC"
    assert report["report_kind"] == "DESCRIPTIVE"
    assert report["arms"]["right"] == {"status": "NO_POSE_TABLE"}
    first, repeated = report["arms"]["left"]["poses"]
    assert first["mapping_posture_matches"] == []
    assert repeated["mapping_posture_matches"] == [
        {"name": sample["name"], "set": "fit", "same_gripper_xyz": True}
    ]
    points = first["keypoints"]
    assert len(points) == 23
    assert points["gripperframe"]["observations"][0]["residual_norm_mm"] == pytest.approx(
        0, abs=1e-8
    )
    (observed,) = points["moving_jaw_sph_tip1"]["observations"]
    assert observed["residual_measured_minus_predicted_mm"] == pytest.approx((bias * 1000).tolist())
    assert observed["residual_norm_mm"] == pytest.approx(float(np.linalg.norm(bias) * 1000))
    assert observed["measured_base_m"] == pytest.approx(truth.tolist())
    assert observed["measured_frame_m"] == pytest.approx(frame_xyz.tolist())
    assert observed["datum_relationship"] == "owner_declared_independent"
    assert np.isfinite(points["camera_box2_corner7"]["predicted_base_m"]).all()
    assert points["camera_box2_corner7"]["observations"] == []
    coverage = report["arms"]["left"]["coverage_by_keypoint"]
    assert coverage["moving_jaw_sph_tip1"] == {
        "poses_with_observation": 1,
        "poses_with_owner_declared_independent_datum": 1,
        "poses_total": 2,
    }
    assert coverage["gripperframe"]["poses_with_observation"] == 2
    assert coverage["camera_box2_corner7"]["poses_with_observation"] == 0
    assert report["arms"]["left"]["frames"]["survey"]["source_sha256"] == datum["sha256"]
    assert report["inputs_sha256"] == reference(survey / "input.json")["sha256"]
    assert (
        report["model"]["units"]["left"]["report_sha256"]
        == reference(root / "evidence-left/joint_map.json")["sha256"]
    )
    assert observed["observation_source_sha256"] == observed_xyz["sha256"]
    assert (
        report["arms"]["left"]["frames"]["survey"]["reference_source_sha256"]
        == references["sha256"]
    )
    assert str(root) not in json.dumps(report)

    # Repack the same retained joint-map observations as the datum survey source.
    # A changed filename cannot turn these bytes into independent observations.
    reused = survey / "survey-raw.json"
    reused.write_bytes((root / "evidence-left/owner_measurements.json").read_bytes())
    registration = json.loads((survey / "datum.json").read_bytes())
    registration["reference_source"] = reference(reused)
    manifest["arms"]["left"]["frames"]["survey"] = write(survey, "datum.json", registration)
    write(survey, "input.json", manifest)
    assert main(["--root", str(root), "--study", str(survey / "input.json")]) == 0
    shared = json.loads(capsys.readouterr().out)["arms"]["left"]
    (observed,) = shared["poses"][0]["keypoints"]["moving_jaw_sph_tip1"]["observations"]
    assert observed["datum_relationship"] == "shared_mapping_source"
    assert (
        shared["coverage_by_keypoint"]["moving_jaw_sph_tip1"][
            "poses_with_owner_declared_independent_datum"
        ]
        == 0
    )


def test_missing_validation_flag_means_fit_in_original_map():
    from kedalion.sim.cage_witness import _overlap

    q = {m + ".pos": 0 for m in MOTORS}
    sample = {"name": "no_validation_field", "q": q, "gripper_position_m": [0, 1, 0]}
    assert _overlap([sample], q, [0, 0, 0]) == [
        {"name": "no_validation_field", "set": "fit", "same_gripper_xyz": False}
    ]


@pytest.mark.parametrize(
    "rotation",
    [
        [[-1, 0, 0], [0, 1, 0], [0, 0, 1]],
        [[1, 0.01, 0], [0, 1, 0], [0, 0, 1]],
        [[1, 0, 0], [0, 1, 0]],
    ],
)
def test_rejects_reflection_shear_and_wrong_shape(rotation):
    from kedalion.sim.cage_witness import Datum

    with pytest.raises(ValueError):
        Datum.model_validate(
            {
                "rotation_to_base": rotation,
                "translation_to_base_m": [0, 0, 0],
                "relationship_to_mapping_datum": "unknown",
                "derivation": "synthetic test",
            }
        )


@pytest.mark.parametrize(
    "change",
    [
        "wrong_side",
        "identity_map",
        "tamper",
        "bad_frame",
        "unknown_keypoint",
        "blank_correspondence",
        "duplicate",
        "row_range",
        "wrong_csv",
        "escape",
    ],
)
def test_bad_evidence_does_not_emit_a_report(
    root, calibrated, tmp_path, change, capsys, monkeypatch
):
    from kedalion.sim import cage_witness
    from kedalion.sim.model import load_arm

    # Use the model-only fixture for format failures. The identity-map case exercises
    # the real verification path before any FK is evaluated.
    refs = tmp_path / "study"
    refs.mkdir()
    q = [m + ".pos" for m in MOTORS]
    csvfile = refs / "p.csv"
    csvfile.write_text(",".join(q + ["x_m", "y_m", "z_m"]) + "\n" + ",".join(["0"] * 9) + "\n")
    if change == "wrong_csv":
        csvfile.write_text(csvfile.read_text().replace("x_m", "y_m"))
    frames = {
        "s": write(
            refs,
            "d.json",
            {
                "rotation_to_base": np.eye(3).tolist(),
                "translation_to_base_m": [0, 0, 0],
                "derivation": "untouched independent fixture",
                "relationship_to_mapping_datum": "unknown",
            },
        )
    }
    obs = {
        "row": 0,
        "keypoint": "gripperframe",
        "frame": "s",
        "xyz_m": [0, 0, 0],
        "correspondence": "synthetic site",
    }
    if change == "bad_frame":
        obs["frame"] = "other"
    if change == "unknown_keypoint":
        obs["keypoint"] = "motor"
    if change == "blank_correspondence":
        obs["correspondence"] = "  "
    if change == "row_range":
        obs["row"] = 1
    ws = write(refs, "w.json", [obs, obs] if change == "duplicate" else [obs])
    if change == "tamper":
        (refs / "w.json").write_text("[]")
    if change == "escape":
        ws["file"] = "../other"
    arms = {
        "bad" if change == "wrong_side" else "left": {
            "poses": reference(csvfile),
            "step25_datum_relationship": "unknown",
            "frames": frames,
            "witnesses": ws,
        }
    }
    write(
        refs,
        "study.json",
        {
            "schema_id": "kedalion.cage-witness-input.v1",
            "source_kind": "OWNER_OBSERVATIONS",
            "calibration_manifest_digest": canonical_digest(calibrated),
            "arms": arms,
        },
    )
    if change != "identity_map":
        from kedalion.sim.model import UnitMap

        unit = UnitMap.model_validate(
            load_unit_maps("configs/sim/joint_mapping.yaml")["left"].model_dump()
            | {"evidence_dir": "planted-evidence"}
        )
        evidence = root / "planted-evidence"
        evidence.mkdir()
        report = write(evidence, "joint_map.json", {"samples": []})
        sums_file = evidence / "SHA256SUMS"
        sums_file.write_text(report["sha256"] + "  joint_map.json\n")
        monkeypatch.setattr(
            cage_witness,
            "prepare_model",
            lambda *_: (
                load_arm("third_party/menagerie/robotstudio_so101/so101.xml"),
                {"left": unit},
                {
                    "units": {
                        "left": {
                            "report_sha256": report["sha256"],
                            "evidence_sha256sums_digest": reference(sums_file)["sha256"],
                        }
                    }
                },
            ),
        )
    assert cage_witness.main(["--root", str(root), "--study", str(refs / "study.json")]) == 2
    output = capsys.readouterr()
    assert output.out == ""
    reason = {
        "wrong_side": "Input should be",
        "identity_map": "PASS",
        "tamper": "digest mismatch",
        "bad_frame": "unknown witness frame",
        "unknown_keypoint": "unknown model keypoint",
        "blank_correspondence": "correspondence",
        "duplicate": "duplicate witness",
        "row_range": "outside pose CSV",
        "wrong_csv": "unique columns",
        "escape": "pattern",
    }
    assert reason[change] in output.err


@pytest.mark.parametrize(
    ("reference_sha", "observation_sha", "map_shas", "expected"),
    [
        (None, "a", [], "unknown"),
        ("a", None, [], "unknown"),
        ("b", "b", [], "common_datum_and_observation_source"),
        ("a", "b", ["b"], "shared_mapping_source"),
        ("a", "b", ["c"], "owner_declared_independent"),
    ],
)
def test_independence_declaration_depends_on_raw_source_coverage(
    reference_sha, observation_sha, map_shas, expected
):
    from kedalion.sim.cage_witness import Datum, Source, _relationship

    def source(letter):
        return Source(file="survey.csv", sha256=letter * 64) if letter else None

    datum = Datum(
        rotation_to_base=np.eye(3).tolist(),
        translation_to_base_m=[0, 0, 0],
        derivation="synthetic registration",
        relationship_to_mapping_datum="owner_declared_independent",
        reference_source=source(reference_sha),
    )
    assert _relationship(datum, source(observation_sha), {s * 64 for s in map_shas}) == expected


def test_empty_raw_observation_cannot_back_an_independence_claim(tmp_path):
    from kedalion.sim.cage_witness import Source

    file = tmp_path / "survey.csv"
    file.touch()
    source = Source.model_validate(reference(file))
    with pytest.raises(ValueError, match="empty"):
        source.read(tmp_path)
