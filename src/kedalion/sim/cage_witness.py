"""F-02 descriptive landmark residuals for existing step-25 pose tables (Table 9)."""

from __future__ import annotations

import argparse
import csv
import io
import math
import sys
from pathlib import Path
from typing import Annotated, Literal

import mujoco
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter, model_validator

from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex, strict_json_loads
from kedalion.safety.units import RESOLUTION
from kedalion.sim.identification import cage_keypoints
from kedalion.sim.model import MOTORS, JointMapping, lerobot_to_model
from kedalion.sim.replay_residual_setup import prepare_model

Digest = Annotated[str, StringConstraints(pattern="^[0-9a-f]{64}$")]
Token = Annotated[str, StringConstraints(pattern="^[A-Za-z0-9][A-Za-z0-9._-]*$")]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Relationship = Literal["owner_declared_independent", "shared_with_mapping", "unknown"]
Vector = Annotated[list[float], Field(min_length=3, max_length=3)]
_POS = [name + ".pos" for name in MOTORS]
_XYZ = ["x_m", "y_m", "z_m"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Source(Input):
    file: Token
    sha256: Digest

    def read(self, directory):
        path = directory / self.file
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"expected a regular archive file: {self.file}")
        data = path.read_bytes()
        if not data:
            raise ValueError(f"empty archive source: {self.file}")
        if sha256_hex(data) != self.sha256:
            raise ValueError(f"source digest mismatch: {self.file}")
        return data


class Datum(Input):
    rotation_to_base: Annotated[list[Vector], Field(min_length=3, max_length=3)]
    translation_to_base_m: Vector
    relationship_to_mapping_datum: Relationship
    derivation: Description
    reference_source: Source | None = None

    @model_validator(mode="after")
    def proper_rotation(self):
        r = np.array(self.rotation_to_base)
        # Numerical representation test only, independent of physical measurement error.
        eps = np.sqrt(np.finfo(float).eps)
        if not np.allclose(r.T @ r, np.eye(3), rtol=0, atol=eps) or not math.isclose(
            float(np.linalg.det(r)), 1.0, rel_tol=0, abs_tol=eps
        ):
            raise ValueError("datum must specify a proper rigid rotation")
        return self


class Witness(Input):
    row: Annotated[int, Field(ge=0)]
    keypoint: Token
    frame: Token
    xyz_m: Vector
    correspondence: Description
    observation_source: Source | None = None


class ArmInput(Input):
    poses: Source
    step25_datum_relationship: Literal["shared_with_mapping", "unknown"]
    frames: dict[Token, Source] = Field(default_factory=dict)
    witnesses: Source | None = None


class Study(Input):
    schema_id: Literal["kedalion.cage-witness-input.v1"]
    source_kind: Literal["SYNTHETIC", "OWNER_OBSERVATIONS"]
    calibration_manifest_digest: Digest
    arms: Annotated[dict[Literal["left", "right"], ArmInput], Field(min_length=1)]


def _load_poses(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    fields = reader.fieldnames or []
    if len(set(fields)) != len(fields) or not set(_POS + _XYZ) <= set(fields):
        raise ValueError("step-25 CSV needs unique columns, six joint readings and gripper XYZ")
    poses = []
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError("incomplete or overlong pose CSV row")
        values = {column: float(row[column]) for column in _POS + _XYZ}
        if not all(map(math.isfinite, values.values())) or not 0 <= values["gripper.pos"] <= 100:
            raise ValueError("pose CSV needs finite readings and gripper 0..100")
        poses.append(({key: values[key] for key in _POS}, [values[key] for key in _XYZ]))
    if not poses:
        raise ValueError("empty pose CSV")
    return poses


def _overlap(samples, q, xyz):
    # Same five-joint posture rule as the D-P archive. Jaw motion leaves gripperframe fixed.
    tolerance = 360.0 / RESOLUTION + math.ulp(360.0)  # Table 1.11
    return [
        {
            "name": p["name"],
            "set": "held_out" if p.get("validation", False) else "fit",
            "same_gripper_xyz": xyz == p["gripper_position_m"],
        }
        for p in samples
        if all(abs(p["q"][key] - q[key]) <= tolerance for key in _POS[:-1])
    ]


def _observation(predicted, measured, measured_base, *, frame, relationship, correspondence):
    delta = (np.asarray(measured_base) - predicted) * 1000
    norm = math.hypot(*delta)
    if not math.isfinite(norm):
        raise ValueError("landmark residual overflows millimetres")
    return {
        "frame": frame,
        "datum_relationship": relationship,
        "correspondence": correspondence,
        "measured_frame_m": measured,
        "measured_base_m": list(measured_base),
        "residual_measured_minus_predicted_mm": delta.tolist(),
        "residual_norm_mm": norm,
    }


def _relationship(datum, observation_source, map_digests):
    reference = datum.reference_source
    if any(s and s.sha256 in map_digests for s in (reference, observation_source)):
        return "shared_mapping_source"
    if reference and observation_source and reference.sha256 == observation_source.sha256:
        return "common_datum_and_observation_source"
    if datum.relationship_to_mapping_datum == "owner_declared_independent" and not (
        reference and observation_source
    ):
        return "unknown"
    return datum.relationship_to_mapping_datum


def _arm_report(directory, arm, model, unit, samples, map_digests):
    readings = _load_poses(arm.poses.read(directory))
    frames = {
        name: Datum.model_validate(strict_json_loads(src.read(directory)))
        for name, src in arm.frames.items()
    }
    verified_sources = set()
    for datum in frames.values():
        if datum.reference_source:
            datum.reference_source.read(directory)
            verified_sources.add((datum.reference_source.file, datum.reference_source.sha256))
    if "step25_base" in frames:
        raise ValueError("step25_base is reserved for the pose table datum")
    witnesses = []
    if arm.witnesses:
        witnesses = TypeAdapter(list[Witness]).validate_python(
            strict_json_loads(arm.witnesses.read(directory))
        )
    mapping = JointMapping.single(unit)
    data = mujoco.MjData(model)
    poses = []
    for row, (q, xyz) in enumerate(readings):
        data.qpos[:] = lerobot_to_model(q, mapping)
        mujoco.mj_forward(model, data)
        base = data.site("baseframe")
        rotation = base.xmat.reshape((3, 3))
        points = {
            name: {
                "predicted_base_m": (rotation.T @ (np.asarray(pos) - base.xpos)).tolist(),
                "observations": [],
            }
            for name, pos in cage_keypoints(model, data).items()
        }
        grip = points["gripperframe"]
        grip["observations"].append(
            _observation(
                grip["predicted_base_m"],
                xyz,
                xyz,
                frame="step25_base",
                relationship=arm.step25_datum_relationship,
                correspondence="Gripperframe XYZ from the step-25 pose CSV",
            )
        )
        poses.append(
            {
                "row": row,
                "q": q,
                "mapping_posture_matches": _overlap(samples, q, xyz),
                "keypoints": points,
            }
        )

    seen = set()
    for w in witnesses:
        if w.row >= len(poses):
            raise ValueError("witness row outside pose CSV")
        if w.frame not in frames:
            raise ValueError(f"unknown witness frame: {w.frame}")
        if w.keypoint not in poses[w.row]["keypoints"]:
            raise ValueError(f"unknown model keypoint: {w.keypoint}")
        key = (w.row, w.keypoint, w.frame)
        if key in seen:
            raise ValueError(f"duplicate witness for row, keypoint and frame: {key}")
        seen.add(key)
        point = poses[w.row]["keypoints"][w.keypoint]
        datum = frames[w.frame]
        source = w.observation_source
        if source and (source.file, source.sha256) not in verified_sources:
            source.read(directory)
            verified_sources.add((source.file, source.sha256))
        measured = np.array(datum.rotation_to_base) @ w.xyz_m + datum.translation_to_base_m
        point["observations"].append(
            _observation(
                point["predicted_base_m"],
                w.xyz_m,
                measured,
                frame=w.frame,
                relationship=_relationship(datum, source, map_digests),
                correspondence=w.correspondence,
            )
            | {"observation_source_sha256": source.sha256 if source else None}
        )
    coverage = {}
    for name in poses[0]["keypoints"]:
        observations = [pose["keypoints"][name]["observations"] for pose in poses]
        coverage[name] = {
            "poses_total": len(poses),
            "poses_with_observation": sum(bool(group) for group in observations),
            "poses_with_owner_declared_independent_datum": sum(
                any(w["datum_relationship"] == "owner_declared_independent" for w in group)
                for group in observations
            ),
        }
    return {
        "status": "REPORTED",
        "pose_table_sha256": arm.poses.sha256,
        "witnesses_sha256": arm.witnesses.sha256 if arm.witnesses else None,
        "frames": {
            name: datum.model_dump(exclude={"reference_source"})
            | {
                "source_sha256": arm.frames[name].sha256,
                "reference_source_sha256": datum.reference_source.sha256
                if datum.reference_source
                else None,
            }
            for name, datum in frames.items()
        },
        "poses": poses,
        "coverage_by_keypoint": coverage,
    }


def build_report(root, study_path):
    root, study_path = Path(root), Path(study_path)
    raw = study_path.read_bytes()
    study = Study.model_validate(strict_json_loads(raw))
    model, units, provenance = prepare_model(root, {study.calibration_manifest_digest})
    arms = {}
    for side in ("left", "right"):
        if side not in study.arms:
            arms[side] = {"status": "NO_POSE_TABLE"}
            continue
        directory = root / units[side].evidence_dir
        report = (directory / "joint_map.json").read_bytes()
        sums = (directory / "SHA256SUMS").read_bytes()
        proof = provenance["units"][side]
        if (
            sha256_hex(report) != proof["report_sha256"]
            or sha256_hex(sums) != proof["evidence_sha256sums_digest"]
        ):
            raise ValueError(f"{side} mapping observations changed after verification")
        map_digests = {line.split("  ", 1)[0] for line in sums.decode("utf-8").splitlines()}
        arms[side] = _arm_report(
            study_path.parent,
            study.arms[side],
            model,
            units[side],
            strict_json_loads(report)["samples"],
            map_digests,
        )
    return {
        "schema_id": "kedalion.cage-witness-report.v1",
        "report_kind": "DESCRIPTIVE",
        "source_kind": study.source_kind,
        "model": provenance,
        "inputs_sha256": sha256_hex(raw),
        "frame_convention": (
            "arm baseframe site; base_m = rotation_to_base @ frame_m + translation_to_base_m"
        ),
        "landmark_definitions": {
            "gripperframe": "Named site origin on the gripper body",
            "jaw": "Centers of fixed_jaw_sph_tip1..3 and moving_jaw_sph_tip1..3 collision spheres",
            "camera": (
                "Corners of collision boxes camera_box1 and camera_box2, "
                "local signs in lexicographic (-1,+1) XYZ order"
            ),
        },
        "arms": arms,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--study", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        encoded = canonical_json_bytes(build_report(args.root, args.study))
    except (ValueError, OSError, csv.Error, KeyError) as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    print(encoded.decode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
