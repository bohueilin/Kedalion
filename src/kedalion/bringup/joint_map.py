"""Seal per-unit read-only joint-map observations and bind accepted maps (Table 9)."""

from __future__ import annotations

import itertools
import json
import math
import os
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from kedalion.bringup.calibration import arm_ids
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.freeze import FreezeRefused, bound_record, freeze
from kedalion.bringup.rig import RigConfig, load_port_identities
from kedalion.safety.config import load_yaml
from kedalion.sim.engine import engine_record
from kedalion.sim.hygiene import ModelSettings
from kedalion.sim.identification import (
    FIT_MOTORS,
    JointMapUnidentifiable,
    fit_body_map,
    roll_map,
)
from kedalion.sim.model import MOTORS, UnitMap, file_sha256, load_arm, load_unit_maps

MAPPING = "configs/sim/joint_mapping.yaml"
RULES = "configs/bringup/joint_map.yaml"
MODEL = "configs/sim/cage.yaml"
REFUSAL = "joint_map_refusal.json"


class CaptureRefusal(ValueError):
    """A post-capture diversity or wrist-reference refusal; the CLI seals the captures."""


def criterion(side):
    if side not in ("left", "right"):
        raise ValueError("joint-map needs follower_left or follower_right")
    return f"block1-17-joint-map-{side}"


def unit_binding(root, side):
    """Physical adapter identity, mirrored calibration and pinned model, without opening a port."""
    bus = "follower_" + side
    _, arm_id = arm_ids(RigConfig.from_yaml(root / "configs/robots/rig.yaml", allow_tbd=True))[bus]
    settings = ModelSettings.from_yaml(root / MODEL)
    identity = load_port_identities(root / "configs/robots/ports.yaml")[bus]
    return {
        "unit": bus,
        "arm_id": arm_id,
        "port_identity": asdict(identity),
        "calibration_sha256": file_sha256(root / "calibration" / (arm_id + ".json")),
        "xml_sha256": file_sha256(root / settings.xml),
        "menagerie_commit": settings.menagerie_commit,
    }


def owner_measurements(root, bus, source):
    """Validate the observation file before device access; jaw endpoints are never inferred."""
    side = bus.removeprefix("follower_")
    criterion(side)
    data = source if isinstance(source, dict) else json.loads(Path(source).read_bytes())
    rules = load_yaml(root / RULES)
    if data["unit"] != bus or data["frame"] != "arm_base":
        raise ValueError("joint-map observations must identify this follower in its arm_base frame")
    if data["method"] not in ("tape", "fiducial"):
        raise ValueError("joint-map method must identify owner tape or fiducial measurements")
    poses = data["poses"]
    names = [p["name"] for p in poses]
    if any(type(p.get("validation", False)) is not bool for p in poses):
        raise ValueError("validation must be an explicit boolean")
    fitting = [p for p in poses if not p.get("validation", False)]
    validation = [p for p in poses if p.get("validation", False)]
    if len(validation) < len(fitting):
        raise ValueError("joint-map needs at least as many held-out validation poses as fit poses")
    if len(fitting) < rules["min_poses"] or len(set(names)) != len(names):
        raise ValueError(
            f"joint-map needs distinct pose names and at least {rules['min_poses']} fit poses (D-Q)"
        )
    if not set(rules["required_references"]) <= {p["name"] for p in fitting}:
        raise ValueError("joint-map needs horizontal and both wrist +/-90 reference poses")
    if any(type(p.get("extension", False)) is not bool for p in poses):
        raise ValueError("extension must be an explicit owner boolean")
    if sum(p.get("extension", False) for p in fitting) < rules["min_fit_extensions"]:
        raise ValueError("D-P needs at least three owner-labeled fit extension poses")
    if not any(p.get("extension", False) for p in validation):
        raise ValueError("D-P needs at least one owner-labeled validation extension pose")
    for pose in poses:
        xyz = pose["gripper_position_m"]
        if len(xyz) != 3 or not all(math.isfinite(v) for v in xyz):
            raise ValueError("joint-map measured gripper positions must be finite triples")
    endpoints = data.get("gripper_endpoints_rad", {})
    if set(endpoints) != {"model_rad_at_0", "model_rad_at_100"} or not all(
        isinstance(v, (float, int)) and math.isfinite(v) for v in endpoints.values()
    ):
        raise ValueError(
            "joint-map needs separately measured gripper endpoint angles; "
            "XYZ cannot identify the jaw"
        )
    if endpoints["model_rad_at_0"] == endpoints["model_rad_at_100"]:
        raise ValueError("joint-map gripper endpoints must be distinct measured angles")
    roll_map(data.get("wrist_roll_marks_deg", {}))
    return data, rules


def validate_captured_postures(samples, rules):
    """D-P owner extension labels and Table 1.11 encoder resolution; no geometric labels."""
    step = rules["encoder_step_deg"]
    # Subtracting calibrated angles can add roundoff at an exact encoder-step boundary.
    tolerance = step + math.ulp(360.0)
    keys = {motor + ".pos" for motor in MOTORS}
    # The jaw joint sits on a child body of the gripperframe site's body in so101.xml, so it
    # cannot move the measured point: duplicates compare the five body joints only (Run 7).
    body_keys = [motor + ".pos" for motor in MOTORS[:5]]
    if any(
        set(p["q"]) != keys or not all(math.isfinite(v) for v in p["q"].values()) for p in samples
    ):
        raise ValueError("every captured posture needs finite calibrated .pos readings")
    validation = [p for p in samples if p.get("validation", False)]
    for motor in FIT_MOTORS:
        readings = [p["q"][motor + ".pos"] for p in validation]
        if max(readings) == min(readings):
            raise CaptureRefusal(f"validation readings must vary for {motor} (D-P)")
    extensions = [
        p for p in samples if not p.get("validation", False) and p.get("extension", False)
    ]
    if not any(
        all(
            a["q"]["shoulder_pan.pos"] != b["q"]["shoulder_pan.pos"]
            for a, b in itertools.combinations(group, 2)
        )
        for group in itertools.combinations(extensions, rules["min_fit_extensions"])
    ):
        raise CaptureRefusal("D-P fit extension poses need three pairwise different pan readings")
    for first, second in itertools.combinations(samples, 2):
        if all(abs(first["q"][key] - second["q"][key]) <= tolerance for key in body_keys):
            raise CaptureRefusal(
                f"duplicate captured postures {first['name']} and {second['name']} "
                "within one encoder step (Table 1.11)"
            )


def record_map(root, bus, source, positions, evidence, run_id, human):
    root, evidence = Path(root), Path(evidence)
    data, rules = owner_measurements(root, bus, source)
    side = bus.removeprefix("follower_")
    if len(positions) != len(data["poses"]):
        raise ValueError("joint-map needs a calibrated sample for every measured pose")
    samples = [pose | {"q": q} for pose, q in zip(data["poses"], positions, strict=True)]
    binding = unit_binding(root, side)
    calibration = json.loads((root / "calibration" / (binding["arm_id"] + ".json")).read_bytes())
    jaw = calibration["gripper"]
    jaw_span = jaw["range_max"] - jaw["range_min"]
    if not math.isfinite(jaw_span) or jaw_span <= 0:
        raise ValueError("gripper calibration needs a finite positive encoder range")
    validate_captured_postures(samples, rules)
    references = {
        p["name"]: p["q"]["wrist_flex.pos"]
        for p in samples
        if p["name"] in ("wrist_positive_90", "wrist_negative_90")
    }
    if references["wrist_positive_90"] * references["wrist_negative_90"] >= 0:
        raise CaptureRefusal("wrist_flex reference readings must be on opposite sides of zero")
    settings = ModelSettings.from_yaml(root / MODEL)
    initial = load_unit_maps(root / MAPPING)[side]
    # The jaw endpoints are supplied by a separate owner observation, not the XYZ fit.
    initial = initial.model_copy(
        update={"gripper": type(initial.gripper)(**data["gripper_endpoints_rad"])}
    )
    report = fit_body_map(
        load_arm(root / settings.xml),
        samples,
        initial,
        wrist_roll_marks_deg=data["wrist_roll_marks_deg"],
        max_residual_mm=rules["max_residual_mm"],
    )
    report["wrist_flex_references_deg"] = references
    label_status = (
        "position-validated map"
        if max(report["residuals_mm"]) <= rules["max_residual_mm"]
        else "position validation failed"
    )
    report["label"] = (
        f"computed {label_status}: ≤ {rules['max_residual_mm']:g} mm at "
        f"{len(report['fit_residuals_mm'])} fit and {len(report['validation_residuals_mm'])} "
        "held-out poses (Table 9), cage keypoints reported"
    )
    values = report["body_map"] | {"gripper": data["gripper_endpoints_rad"]}
    # The engine sits beside the binding, never inside it: no consumer compares it (D-R).
    report |= {"binding": binding, "engine": engine_record(), "samples": samples, "map": values}
    seal_measurement(
        evidence,
        {"joint_map.json": report, "owner_measurements.json": data},
        {
            "joint_map_rules.yaml": root / RULES,
            "calibration.json": root / "calibration" / (binding["arm_id"] + ".json"),
        },
    )
    record, path = record_measurement(
        root,
        evidence,
        criterion=criterion(side),
        threshold=float(rules["max_residual_mm"]),
        unit="mm",
        comparator="<=",
        run_id=run_id,
        measured_value=max(report["residuals_mm"]),
        measurements={key: report[key] for key in ("fit_residuals_mm", "validation_residuals_mm")},
        supervising_human=human,
        label=report["label"],
    )
    if record.outcome == "PASS":
        edits = {("units", side, key): value for key, value in values.items()}
        edits |= {
            ("units", side, "status"): "identified",
            ("units", side, "evidence"): path.relative_to(root).as_posix(),
            ("units", side, "evidence_dir"): Path(os.path.relpath(evidence, root)).as_posix(),
        }
        freeze(
            root,
            MAPPING,
            "config_version",
            edits,
            {criterion(side): record},
            check=load_unit_maps,
            frozen_by=human,
        )
    return record, path, report


def seal_refusal(root, bus, owner, positions, evidence, run_id, human, error):
    """Seal the captures of a refused map; the sealed directory is the refusal record.

    Writes no exit record and edits no mapping. Called by the CLI after `record_map` raises
    CaptureRefusal or JointMapUnidentifiable; `record_map` itself never writes on refusal."""
    root = Path(root)
    binding = unit_binding(root, bus.removeprefix("follower_"))
    payload = {
        "refusal": {"class": type(error).__name__, "message": str(error)},
        "captured_positions": {
            pose["name"]: q for pose, q in zip(owner["poses"], positions, strict=True)
        },
        "binding": binding,
        "engine": engine_record(),
        "diagnostics": error.report if isinstance(error, JointMapUnidentifiable) else None,
        "run_id": run_id,
        "supervising_human": human,
        "recorded_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    seal_measurement(
        Path(evidence),
        {REFUSAL: payload, "owner_measurements.json": owner},
        {
            "joint_map_rules.yaml": root / RULES,
            "calibration.json": root / "calibration" / (binding["arm_id"] + ".json"),
        },
    )


def require_identified_unit(root, side, unit: UnitMap):
    """Require a PASS bound to this unit, calibration, model and exact accepted map."""
    root = Path(root)
    try:
        name = criterion(side)
        expected_path = f"exit/{name}.json"
        if unit.status != "identified" or unit.evidence != expected_path or not unit.evidence_dir:
            raise ValueError("requires a matching PASS exit record and sealed observations")
        evidence = root / unit.evidence_dir
        bound_record(root, name, evidence, accept=("PASS",))
        report = json.loads((evidence / "joint_map.json").read_bytes())
        if report["binding"] != unit_binding(root, side):
            raise ValueError("unit, calibration or pinned model changed")
        actual = {m: getattr(unit, m).model_dump() for m in MOTORS}
        if report["map"] != actual:
            raise ValueError("configured map differs from the accepted observations")
    except (OSError, ValueError, KeyError, FreezeRefused) as error:
        raise ValueError(f"joint-map {side}: {error}") from error
