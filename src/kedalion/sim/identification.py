"""Per-unit identification from XYZ plus independent wrist-roll marks (Table 9, D-M).

The fixed gripperframe does not identify jaw endpoints or wrist-roll orientation from
noisy XYZ. The owner supplies those angular observations; XYZ fits the other four joints.
"""

from __future__ import annotations

import itertools
import math

import mujoco
import numpy as np

from kedalion.sim.model import MOTORS, JointMapping, lerobot_to_model

FIT_MOTORS = MOTORS[:4]


class JointMapUnidentifiable(ValueError):
    """A refused identification retains its competing-candidate diagnostics."""

    def __init__(self, message, report):
        self.report = report
        super().__init__(f"{message}; second-best candidate={report['second_best_candidate']}")


def roll_map(marks):
    """D-M: calibrated position at the physical neutral and marked positive quarter turn."""
    if set(marks) != {"neutral", "positive_90"} or not all(
        isinstance(v, (int, float)) and math.isfinite(v) for v in marks.values()
    ):
        raise ValueError("wrist_roll needs finite calibrated neutral and positive_90 marks")
    delta = marks["positive_90"] - marks["neutral"]
    if delta == 0:
        raise ValueError("wrist_roll marks must be distinct")
    sign = math.copysign(1.0, delta)
    return {"scale": sign, "offset_rad": -sign * math.radians(marks["neutral"])}


def _intersect(first, second):
    return [(max(a, c), min(b, d)) for a, b in first for c, d in second if max(a, c) <= min(b, d)]


def _allowed_arc(a, b, c, squared_limit):
    """Principal rotations whose squared XYZ residual c+a*cos(t)+b*sin(t) meets the limit."""
    amplitude = math.hypot(a, b)
    if amplitude <= np.finfo(float).eps * max(abs(c), squared_limit):
        return [(-math.pi, math.pi)] if c <= squared_limit else []
    ratio = (squared_limit - c) / amplitude
    if ratio >= 1:
        return [(-math.pi, math.pi)]
    if ratio < -1:
        return []
    half = math.acos(ratio)
    start = (math.atan2(b, a) + half + math.pi) % math.tau - math.pi
    end = start + math.tau - 2 * half
    return [(start, end)] if end <= math.pi else [(start, math.pi), (-math.pi, end - math.tau)]


def offset_report(model, q, targets, *, max_residual_mm):
    """D-P: single-offset feasible arcs, with other fitted offsets held fixed; not a bound."""
    site = model.site("gripperframe").id
    data = mujoco.MjData(model)
    ranges = {}
    for name in FIT_MOTORS:
        joint = model.joint(name).id
        feasible = [(-math.pi, math.pi)]
        for values, target in zip(q, targets, strict=True):
            data.qpos[:] = values
            mujoco.mj_forward(model, data)
            point, center, axis = data.site_xpos[site], data.xanchor[joint], data.xaxis[joint]
            lever = point - center
            u = lever - axis * np.dot(axis, lever)
            v = np.cross(axis, u)
            a = point - u - target
            feasible = _intersect(
                feasible,
                _allowed_arc(
                    2 * np.dot(a, u),
                    2 * np.dot(a, v),
                    float(np.dot(a, a) + np.dot(u, u)),
                    (max_residual_mm / 1000) ** 2,
                ),
            )
        ranges[name] = feasible
    return {
        "not_a_bound": True,
        "condition": "single-offset variation; other fitted offsets held fixed",
        "feasible_ranges_deg": {
            name: [[math.degrees(lo), math.degrees(hi)] for lo, hi in arcs]
            for name, arcs in ranges.items()
        },
    }


def cage_keypoints(model, data):
    """Report the existing pinned cage jaw tips and collision-camera box corners."""
    points = {"gripperframe": data.site("gripperframe").xpos.tolist()}
    for jaw in ("fixed", "moving"):
        for index in (1, 2, 3):
            name = f"{jaw}_jaw_sph_tip{index}"
            points[name] = data.geom(name).xpos.tolist()
    for name in ("camera_box1", "camera_box2"):
        geom = model.geom(name).id
        rotation = data.geom_xmat[geom].reshape(3, 3)
        for corner, signs in enumerate(itertools.product((-1, 1), repeat=3)):
            points[f"{name}_corner{corner}"] = (
                data.geom_xpos[geom] + rotation @ (model.geom_size[geom] * signs)
            ).tolist()
    return points


def fit_body_map(model, poses, initial, *, wrist_roll_marks_deg, max_residual_mm):
    """Enumerate four-joint signs, fit offsets on reference poses, validate on held-out poses.

    Numerical convergence uses machine precision and a work budget, not measured thresholds.
    Wrist-roll sign/offset comes only from physical marks and is fixed throughout the XYZ fit.
    """
    if not poses:
        raise ValueError("joint mapping needs reference poses")
    expected = set(JointMapping.single(initial).lerobot_keys())
    if any(set(p["q"]) != expected for p in poses):
        raise ValueError("every reference needs all calibrated .pos keys")
    q = np.asarray([lerobot_to_model(p["q"], JointMapping.single(initial)) for p in poses])
    target = np.asarray([p["gripper_position_m"] for p in poses], dtype=float)
    if target.shape != (len(poses), 3) or not np.isfinite(target).all() or not np.isfinite(q).all():
        raise ValueError("joint positions and gripper XYZ must be finite triples")
    fit_indices = [i for i, p in enumerate(poses) if not p.get("validation", False)]
    validation_indices = [i for i, p in enumerate(poses) if p.get("validation", False)]
    if not fit_indices or len(validation_indices) < len(fit_indices):
        raise ValueError(
            "joint-map needs at least as many held-out validation poses as fitted poses"
        )
    roll = roll_map(wrist_roll_marks_deg)
    q[:, :-1] = [[math.radians(p["q"][m + ".pos"]) for m in MOTORS[:-1]] for p in poses]
    q[:, 4] = roll["scale"] * q[:, 4] + roll["offset_rad"]
    data = mujoco.MjData(model)
    site = model.site("gripperframe").id
    jac = np.zeros((3, model.nv))
    eps = np.sqrt(np.finfo(float).eps)

    def residual(signs, offsets, indices=fit_indices):
        errors, jacobians = [], []
        for i in indices:
            values, xyz = q[i], target[i]
            data.qpos[:] = values
            data.qpos[:4] = signs * values[:4] + offsets
            mujoco.mj_forward(model, data)
            errors.extend(data.site_xpos[site] - xyz)
            mujoco.mj_jacSite(model, data, jac, None, site)
            jacobians.extend(jac[:, :4].copy())
        return np.asarray(errors), np.asarray(jacobians)

    candidates = []
    for candidate in itertools.product((1.0, -1.0), repeat=len(FIT_MOTORS)):
        signs, offsets = np.asarray(candidate), np.zeros(len(candidate))
        error, matrix = residual(signs, offsets)
        for _ in range(128):  # numerical work budget, not an acceptance threshold
            step = np.linalg.lstsq(matrix, -error, rcond=None)[0]
            if np.linalg.norm(step) <= eps:
                break
            scale = 1.0
            while scale > np.finfo(float).eps:
                trial = offsets + scale * step
                updated, derivative = residual(signs, trial)
                if np.linalg.norm(updated) < np.linalg.norm(error):
                    offsets, error, matrix = trial, updated, derivative
                    break
                scale /= 2
            else:
                break
        candidates.append((float(np.linalg.norm(error)), signs, offsets, error, matrix))
    candidates.sort(key=lambda c: c[0])
    _, signs, offsets, error, matrix = candidates[0]
    alternatives = []
    for _, other, other_offsets, other_error, _ in candidates[1:]:
        separation = np.linalg.norm((other_error - error).reshape(-1, 3), axis=1) * 1000
        held_out_error, _ = residual(other, other_offsets, validation_indices)
        held_out_residuals = np.linalg.norm(held_out_error.reshape(-1, 3), axis=1) * 1000
        alternatives.append(
            {
                "signs": dict(zip(FIT_MOTORS, other.tolist(), strict=True)),
                "offsets_rad": dict(zip(FIT_MOTORS, other_offsets.tolist(), strict=True)),
                "residuals_mm": (
                    np.linalg.norm(other_error.reshape(-1, 3), axis=1) * 1000
                ).tolist(),
                "fit_prediction_separation_mm": separation.tolist(),
                "validation_residuals_mm": held_out_residuals.tolist(),
                "fit_prediction_ambiguous": bool(np.all(separation <= 2 * max_residual_mm)),
                "validation_ambiguous": bool(np.all(held_out_residuals <= max_residual_mm)),
            }
        )
    second_report = alternatives[0]
    best_validation_error, _ = residual(signs, offsets, validation_indices)
    diagnostics = {
        "fit_residuals_mm": (np.linalg.norm(error.reshape(-1, 3), axis=1) * 1000).tolist(),
        "validation_residuals_mm": (
            np.linalg.norm(best_validation_error.reshape(-1, 3), axis=1) * 1000
        ).tolist(),
        "best_candidate": {
            "signs": dict(zip(FIT_MOTORS, signs.tolist(), strict=True)),
            "offsets_rad": dict(zip(FIT_MOTORS, offsets.tolist(), strict=True)),
        },
        "second_best_candidate": second_report,
        "alternative_candidates": alternatives,
    }
    if np.linalg.matrix_rank(matrix) < len(FIT_MOTORS):
        raise JointMapUnidentifiable(
            "insufficient reference-pose excitation (degenerate input)",
            diagnostics
            | {"candidate_order": "tie-broken by floating-point rounding; not informative"},
        )
    ambiguous = set()
    for candidate in alternatives:
        if candidate["fit_prediction_ambiguous"] or candidate["validation_ambiguous"]:
            ambiguous.update(
                name
                for name, sign in zip(FIT_MOTORS, signs, strict=True)
                if candidate["signs"][name] != sign
            )
    if ambiguous:
        raise JointMapUnidentifiable(
            f"sign unidentifiable for {', '.join(sorted(ambiguous))}; add poses that move them",
            diagnostics,
        )
    fitted_q = q[fit_indices].copy()
    fitted_q[:, :4] = fitted_q[:, :4] * signs + offsets
    offsets_report = offset_report(
        model,
        fitted_q,
        target[fit_indices],
        max_residual_mm=max_residual_mm,
    )
    all_errors, _ = residual(signs, offsets, range(len(poses)))
    residuals = (np.linalg.norm(all_errors.reshape(-1, 3), axis=1) * 1000).tolist()
    pose_reports = []
    for index, pose in enumerate(poses):
        data.qpos[:] = q[index]
        data.qpos[:4] = signs * q[index, :4] + offsets
        mujoco.mj_forward(model, data)
        row = {
            "name": pose["name"],
            "validation": bool(pose.get("validation", False)),
            "predicted_gripper_position_m": data.site_xpos[site].tolist(),
            "measured_gripper_position_m": target[index].tolist(),
            "residual_mm": residuals[index],
        }
        if row["validation"]:
            row |= {
                "cage_keypoints_m": cage_keypoints(model, data),
                "cage_keypoints_report_only": True,
            }
        pose_reports.append(row)
    return {
        "pose_reports": pose_reports,
        "body_map": {
            motor: {"scale": float(sign), "offset_rad": math.remainder(float(offset), math.tau)}
            for motor, sign, offset in zip(FIT_MOTORS, signs, offsets, strict=True)
        }
        | {"wrist_roll": roll},
        "residuals_mm": residuals,
        "fit_residuals_mm": [residuals[i] for i in fit_indices],
        "validation_residuals_mm": [residuals[i] for i in validation_indices],
        "second_best_candidate": second_report,
        "alternative_candidates": alternatives,
        "offset_report": offsets_report,
        "wrist_roll_marks_deg": wrist_roll_marks_deg,
        "wrist_roll_positive_90_model_deg": roll["scale"] * wrist_roll_marks_deg["positive_90"]
        + math.degrees(roll["offset_rad"]),
        "jacobian_rank": int(np.linalg.matrix_rank(matrix)),
        "jacobian_condition": float(np.linalg.cond(matrix)),
    }
