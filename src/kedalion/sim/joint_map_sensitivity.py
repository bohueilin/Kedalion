"""D-P/D-Q synthetic sensitivity study for the pinned single-arm position-map gate."""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

import mujoco
import numpy as np

from kedalion.bringup.joint_map import (
    MODEL,
    RULES,
    CaptureRefusal,
    owner_measurements,
    validate_captured_postures,
)
from kedalion.evidence.canonical import canonical_digest
from kedalion.safety.config import load_yaml
from kedalion.sim.hygiene import ModelSettings
from kedalion.sim.identification import JointMapUnidentifiable, cage_keypoints, fit_body_map
from kedalion.sim.model import (
    MOTORS,
    JointMapping,
    UnitMap,
    file_sha256,
    lerobot_to_model,
    load_arm,
)
from kedalion.sim.replay_residual_setup import compile_study_model
from kedalion.sim.study_inputs import config_snapshot
from kedalion.stats import wilson_interval

BODY = MOTORS[:-1]
# Existing FK test fixture, tests/sim/test_joint_map_identification.py::planted.
EXTENSION_DEG = (76.032, -73.82, 1.4004, -29.194)


def _maps(model):
    lo, hi = model.jnt_range[model.joint("gripper").id]
    base = {
        "status": "identity-assumption",
        "gripper": {"model_rad_at_0": float(lo), "model_rad_at_100": float(hi)},
        **{m: {"offset_rad": 0.0, "scale": 1.0} for m in BODY},
    }
    truth = base | {
        m: {"offset_rad": (i - 2) / 100, "scale": -1.0 if m == "elbow_flex" else 1.0}
        for i, m in enumerate(BODY)
    }
    return UnitMap.model_validate(base), UnitMap.model_validate(truth)


def _reading(angles, jaw_pct, truth, step):
    readings = {}
    for name, degree in zip(BODY, angles, strict=True):
        joint = getattr(truth, name)
        calibrated = (degree - math.degrees(joint.offset_rad)) / joint.scale
        readings[name + ".pos"] = round(calibrated / step) * step
    return readings | {"gripper.pos": float(jaw_pct)}


def _fk(model, data, mapping, q):
    data.qpos[:] = lerobot_to_model(q, mapping)
    mujoco.mj_forward(model, data)


def _signals(model, truth, step, n, trial, seed, noise_sd_mm, bias_mm, n_audit):
    if n < 5:
        raise ValueError("generator requires three fit extensions and two wrist references")
    sources = np.random.SeedSequence([seed, trial]).spawn(4)
    fit_rng, val_rng, noise, audit = [np.random.Generator(np.random.PCG64(s)) for s in sources]
    limits = np.rad2deg(model.jnt_range[[model.joint(m).id for m in BODY]])
    data = mujoco.MjData(model)
    mapping = JointMapping.single(truth)
    rows = []
    for held, rng in ((False, fit_rng), (True, val_rng)):
        for i in range(n):
            angles = rng.uniform(limits[:, 0], limits[:, 1])
            jaw = rng.uniform(0, 100)
            extension = (held and i == 0) or (not held and i < 3)
            name = f"{'validation' if held else 'fit'}-{i}"
            if extension:
                angles[1:] = EXTENSION_DEG
                if not held:
                    angles[0] = (-30.0, 0.0, 30.0)[i]
                    if i == 1:
                        name = "horizontal"
            elif not held and i in (3, 4):
                angles[3] = 90.0 if i == 3 else -90.0
                name = "wrist_positive_90" if i == 3 else "wrist_negative_90"
            q = _reading(angles, jaw, truth, step)
            _fk(model, data, mapping, q)
            xyz = (
                data.site("gripperframe").xpos + (bias_mm + noise.normal(0, noise_sd_mm, 3)) / 1000
            )
            rows.append(
                {
                    "name": name,
                    "validation": held,
                    "extension": extension,
                    "q": q,
                    "gripper_position_m": xyz.tolist(),
                }
            )
    draws = [
        _reading(audit.uniform(limits[:, 0], limits[:, 1]), audit.uniform(0, 100), truth, step)
        for _ in range(n_audit)
    ]
    return rows, draws


def _separation(rows, audits, step):
    # The capture gate compares five body joints. Jaw variation alone cannot distinguish a posture.
    def steps(frame):
        return np.rint([frame[m + ".pos"] / step for m in BODY]).astype(np.int64)

    capture = np.stack([steps(row["q"]) for row in rows])
    seen = set()
    distances = []
    for q in audits:
        current = steps(q)
        distances.append(int(np.max(abs(capture - current), axis=1).min()))
        key = tuple(current)
        if key in seen:
            raise ValueError("audit generator repeated a quantized posture")
        seen.add(key)
    smallest = min(distances)
    if smallest <= 1:
        raise ValueError("audit generator repeated a captured posture within one step")
    return smallest


def _audit(model, truth, fitted, draws):
    data = mujoco.MjData(model)
    maximum = {}
    truth_map = JointMapping.single(truth)
    result_map = JointMapping.single(fitted)
    for q in draws:
        _fk(model, data, truth_map, q)
        reference = cage_keypoints(model, data)
        _fk(model, data, result_map, q)
        prediction = cage_keypoints(model, data)
        for name, point in prediction.items():
            error = 1000 * math.dist(reference[name], point)
            maximum[name] = max(maximum.get(name, 0.0), error)
    return maximum


def _rate(k, n):
    return {
        "k": k,
        "n": n,
        "rate": k / n if n else None,
        "wilson95": list(wilson_interval(k, n)) if n else None,
    }


def _trial(
    root, model, initial, truth, rules, n, trial, seed, noise, bias, n_audit, owner_refs=None
):
    rows, audit = _signals(
        model, truth, rules["encoder_step_deg"], n, trial, seed, noise, bias, n_audit
    )
    marks = {
        "neutral": -math.degrees(truth.wrist_roll.offset_rad) / truth.wrist_roll.scale,
        "positive_90": (90 - math.degrees(truth.wrist_roll.offset_rad)) / truth.wrist_roll.scale,
    }
    owner = {
        "unit": "follower_left",
        "frame": "arm_base",
        "method": "fiducial",
        "poses": rows,
        "wrist_roll_marks_deg": marks,
        "gripper_endpoints_rad": truth.gripper.model_dump(),
    }
    record = {
        "trial": trial,
        "eligible": False,
        "acceptance": "refused",
        "reason": None,
        "audit_max_mm": None,
        "poses": {"fit": n, "validation": n, "audit": n_audit},
        "min_audit_distance_to_capture_steps": _separation(rows, audit, rules["encoder_step_deg"]),
        "capture_posture_sha256": canonical_digest([r["q"] for r in rows]),
        "measured_xyz_sha256": canonical_digest([r["gripper_position_m"] for r in rows]),
        "audit_posture_sha256": canonical_digest(audit),
    }
    if owner_refs is not None:
        owner.update(owner_refs)
        try:
            owner_measurements(root, "follower_left", owner)
        except ValueError as e:
            return record | {"reason": "owner_reference", "detail": str(e)}
        marks = owner["wrist_roll_marks_deg"]
        # record_map uses the separate owner endpoint observations before fitting the body.
        initial = initial.model_copy(
            update={"gripper": type(initial.gripper)(**owner["gripper_endpoints_rad"])}
        )
    else:
        owner_measurements(root, "follower_left", owner)
    try:
        validate_captured_postures(rows, rules)
    except CaptureRefusal as e:
        return record | {"reason": "capture_diversity", "detail": str(e)}
    wrists = [
        r["q"]["wrist_flex.pos"]
        for r in rows
        if r["name"] in ("wrist_positive_90", "wrist_negative_90")
    ]
    if math.prod(wrists) >= 0:
        return record | {"reason": "wrist_reference_polarity"}
    record["eligible"] = True
    try:
        fit = fit_body_map(
            model,
            rows,
            initial,
            wrist_roll_marks_deg=marks,
            max_residual_mm=rules["max_residual_mm"],
        )
    except JointMapUnidentifiable as e:
        rank = "candidate_order" in e.report
        return record | {
            "reason": "rank" if rank else "sign_ambiguity",
            "fit_max_mm": max(e.report["fit_residuals_mm"]),
            "validation_max_mm": max(e.report["validation_residuals_mm"]),
        }
    record.update(
        fit_max_mm=max(fit["fit_residuals_mm"]),
        validation_max_mm=max(fit["validation_residuals_mm"]),
    )
    if max(fit["residuals_mm"]) > rules["max_residual_mm"]:
        return record | {"reason": "position_residual"}
    fitted = UnitMap.model_validate(initial.model_dump() | fit["body_map"])
    return record | {"acceptance": "accepted", "audit_max_mm": _audit(model, truth, fitted, audit)}


def run_study(root, *, seed, trials, audit_poses, noise_sd_mm, bias_mm, max_poses):
    return _run_study(
        root,
        seed=seed,
        trials=trials,
        audit_poses=audit_poses,
        noise_sd_mm=noise_sd_mm,
        bias_mm=bias_mm,
        max_poses=max_poses,
    )


def _run_study(
    root, *, seed, trials, audit_poses, noise_sd_mm, bias_mm, max_poses, references=None
):
    root = Path(root)
    if type(seed) is not int or seed < 0:
        raise ValueError("seed must be a nonnegative integer")
    if any(type(v) is not int or v < 1 for v in (trials, audit_poses, max_poses)):
        raise ValueError("positive integral trial count, audit count and pose budget required")
    if (
        type(noise_sd_mm) not in (int, float)
        or not math.isfinite(noise_sd_mm)
        or noise_sd_mm < 0
        or len(bias_mm) != 3
        or any(type(v) not in (int, float) or not math.isfinite(v) for v in bias_mm)
    ):
        raise ValueError("specify finite XYZ bias and nonnegative independent noise SD in mm")
    with config_snapshot(root, (RULES, MODEL)) as (snapshot, digests):
        return _study(
            root,
            snapshot,
            digests,
            seed,
            trials,
            audit_poses,
            noise_sd_mm,
            bias_mm,
            max_poses,
            references,
        )


def _study(
    root, snapshot, digests, seed, trials, audit_poses, noise_sd_mm, bias_mm, max_poses, references
):
    rules = load_yaml(snapshot / RULES)
    n = rules["min_poses"]
    budget = trials * (2 * n + audit_poses)
    if budget > max_poses:
        raise ValueError(f"{budget} generated poses exceed budget {max_poses}")
    settings = ModelSettings.from_yaml(snapshot / MODEL)
    model, model_inputs = compile_study_model(root / settings.xml, settings, loader=load_arm)
    initial, truth = _maps(model)
    owner_refs = references(truth) if references is not None else None
    ref = rules["max_residual_mm"]
    rows = [
        _trial(
            snapshot,
            model,
            initial,
            truth,
            rules,
            n,
            i,
            seed,
            noise_sd_mm,
            np.asarray(bias_mm),
            audit_poses,
            owner_refs,
        )
        for i in range(trials)
    ]
    eligible = sum(r["eligible"] for r in rows)
    accepted = [r for r in rows if r["acceptance"] == "accepted"]
    worst = [max(row["audit_max_mm"].values()) for row in accepted]
    return {
        "schema_id": "kedalion.joint-map-sensitivity.v1",
        "scope": "SIMULATION_ONLY",
        "reference_mm": ref,
        "threshold_source": RULES
        + " / Table 9 gripperframe residual; audit comparison descriptive",
        "model": {
            **({"fit_only_owner_reference_inputs": owner_refs} if owner_refs is not None else {}),
            "truth_source": (
                "test_joint_map_identification.planted body signs and offsets, "
                "pinned MJCF jaw endpoints"
            ),
            "map_truth": truth.model_dump(exclude={"status", "evidence", "evidence_dir"}),
            "noise_sd_mm_per_axis": float(noise_sd_mm),
            "shared_translation_mm": list(bias_mm),
            "noise_model": (
                "XYZ measurement = planted gripperframe + constant translation + "
                "iid Gaussian noise per pose and axis. Audit FK uses unbiased truth."
            ),
            "pose_generator": (
                "Uniform MJCF body ranges, quantized calibrated readings. "
                "Three fixture extensions at -30/0/+30 degrees and two wrist "
                "references. Independent held-out/audit streams."
            ),
            "extension_lift_elbow_wrist_roll_deg": list(EXTENSION_DEG),
            "encoder_step_deg": rules["encoder_step_deg"],
            **model_inputs,
            "mjcf_sha256": model_inputs["xml_sha256"],
            "config_sha256": digests,
            "joint_map_rules_sha256": digests[RULES],
            "numpy": np.__version__,
            "source_sha256": {
                "kedalion.sim.joint_map_sensitivity": file_sha256(__file__),
                **{
                    f.__module__: file_sha256(sys.modules[f.__module__].__file__)
                    for f in (
                        fit_body_map,
                        owner_measurements,
                        lerobot_to_model,
                        config_snapshot,
                        compile_study_model,
                    )
                },
            },
            "rng": "PCG64, SeedSequence([seed, trial]).spawn(4) for fit/validation/noise/audit",
        },
        "seed": seed,
        "planned_poses": budget,
        "max_poses": max_poses,
        "counts": {
            "requested": trials,
            "eligible": eligible,
            "accepted": len(accepted),
            "refused_by_reason": dict(
                Counter(r["reason"] for r in rows if r["acceptance"] == "refused")
            ),
        },
        "accepted_given_eligible": _rate(len(accepted), eligible),
        "accepted_audit_any_landmark_above_reference": _rate(
            sum(v > ref for v in worst), len(accepted)
        ),
        "accepted_audit_gripperframe_above_reference": _rate(
            sum(r["audit_max_mm"]["gripperframe"] > ref for r in accepted), len(accepted)
        ),
        "accepted_audit_worst_mm": max(worst, default=None),
        "trial_results": rows,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--trials", type=int, required=True)
    p.add_argument("--audit-poses", type=int, required=True)
    p.add_argument("--max-poses", type=int, required=True)
    p.add_argument("--noise-sd-mm", type=float, required=True)
    p.add_argument("--bias-mm", type=float, nargs=3, required=True)
    try:
        result = run_study(Path.cwd(), **vars(p.parse_args(argv)))
    except (OSError, ValueError) as e:
        print(f"cannot run sensitivity study: {e}", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
