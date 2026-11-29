"""Join original relative-motion trajectories by observed start, donor forcing and clock."""

import math

import mujoco
import numpy as np

from kedalion.sim.imitation_group_contrast import matched_group_errors
from kedalion.sim.relative_motion_reference import _close


def _array(trace, key, shape):
    if key not in trace:
        raise ValueError(f"missing trace field {key}")
    value = np.asarray(trace[key])
    if value.shape != shape or value.dtype.kind not in "ifu" or not np.isfinite(value).all():
        raise ValueError(f"incorrect shape or values in {key}")
    return value


def _same(left, right, field):
    if not np.array_equal(left, right):
        raise ValueError(f"trajectory mismatch in {field}")


def _profile(value, ticks):
    values = np.asarray(value)
    if (
        values.shape != (ticks + 1,)
        or values.dtype.kind not in "ifu"
        or not np.isfinite(values).all()
        or values[0] != 0
        or np.any(np.abs(values) > 1)
    ):
        raise ValueError("expected a complete bounded donor profile from zero")
    return values


def _model_errors(trace, model, profile, response, right_translation):
    """Recover measured site positions and the complete prescribed donor motion."""
    groups, signs = trace["group"], trace["direction"]
    measured = trace["next_error_m"]
    clocks = _profile(profile, measured.shape[1])
    if model.nq != 6:
        raise ValueError("expected the original six-joint single-arm model")
    translation = np.asarray(right_translation, dtype=float)
    if translation.shape != (3,) or not np.isfinite(translation).all():
        raise ValueError("invalid synthetic right-arm base translation")
    data = mujoco.MjData(model)
    midpoint = model.jnt_range.mean(axis=1)
    width = np.ptp(model.jnt_range[:3], axis=1)
    site = model.site("gripperframe").id

    def positions(states):
        points = []
        for q in states:
            data.qpos[:] = midpoint
            data.qpos[: len(q)] = q
            mujoco.mj_kinematics(model, data)
            points.append(data.site_xpos[site].copy())
        return np.asarray(points)

    result = np.empty(measured.shape, dtype=float)
    for e, (g, sign) in enumerate(zip(groups, signs, strict=True)):
        rng = np.random.Generator(np.random.PCG64(61200 + int(g)))
        donor, receiver = (
            rng.uniform(midpoint[:3] - width / 8, midpoint[:3] + width / 8) for _ in range(2)
        )
        amp = sign * rng.uniform(-1.0, 1.0, 3) * width / 32
        path = donor + clocks[:, None] * amp
        initial = positions([donor, receiver])
        if response is None:
            q0 = np.tile(midpoint, 2)
            q0[:3], q0[6:9] = donor, receiver
            _close(trace["q_before"][e, 0], q0, "original native opening")
            target = np.broadcast_to(midpoint, (len(path) - 1, len(midpoint))).copy()
            target[:, :3] = path[1:]
            _close(trace["goal_rad"][e, :, :6], target, "complete native donor commands")
            _close(trace["left_initial_m"][e], initial[0], "native opening donor site")
            _close(
                trace["right_initial_m"][e],
                initial[1] + translation,
                "native opening receiver site",
            )
            pose = trace["q_after"][e]
            left, right = positions(pose[:, :6]), positions(pose[:, 6:])
            _close(trace["left_site_m"][e], left, "native donor site FK")
            _close(trace["right_site_m"][e], right + translation, "native receiver site FK")
        else:
            poses = trace["paired"][e]
            _close(poses[:, :3], path[:-1], "original donor forcing")
            _close(poses[0, 3:6], receiver, "original receiver opening")
            _close(
                poses[:, 6:],
                np.broadcast_to(np.r_[donor, receiver], poses[:, 6:].shape),
                "opening references",
            )
            left, right = positions(path[1:]), positions(trace["right_after"][e])
        result[e] = (left - initial[0]) - (right - initial[1])
    _close(measured, result, "all next-step gripperframe errors including the terminal sample")
    return result


def _original_run(trace, response, model, profile, right_translation):
    ids = np.asarray(trace["group"])
    if (
        ids.dtype.kind not in "iu"
        or ids.ndim != 1
        or not len(ids)
        or len(ids) % 2
        or np.any(ids < 0)
        or len(set(ids[::2])) != len(ids) // 2
    ):
        raise ValueError("expected complete original twin groups")
    _same(ids[::2], ids[1::2], "group pairs")
    signs = _array(trace, "direction", ids.shape)
    _same(signs, np.tile([-1, 1], len(ids) // 2), "twin directions")
    errors = np.asarray(trace["next_error_m"])
    if errors.ndim != 3 or not errors.shape[1]:
        raise ValueError("expected next-step XYZ observations")
    n, t = len(ids), errors.shape[1]
    errors = _array(trace, "next_error_m", (n, t, 3))
    common = {"group": ids, "direction": signs}
    if "current_error_m" in trace or model is not None:
        current = _array(trace, "current_error_m", (n, t, 3))
        _same(current[:, 1:], errors[:, :-1], "successive measured errors")
        if model is not None:
            _close(current[:, 0], np.zeros((n, 3)), "opening relative error")
    if "donor_profile" in trace:
        common["donor_profile"] = _profile(trace["donor_profile"], t)
        if profile is not None:
            _same(common["donor_profile"], _profile(profile, t), "declared donor profile")
    if response is None:
        before = _array(trace, "q_before", (n, t, 12))
        after = _array(trace, "q_after", (n, t, 12))
        _same(after[:, :-1], before[:, 1:], "native state continuity")
        each = [_array(trace, k, (n, t, 3)) for k in ("left_site_m", "right_site_m")]
        start = [_array(trace, k, (n, 3)) for k in ("left_initial_m", "right_initial_m")]
        _same(
            (each[0] - start[0][:, None]) - (each[1] - start[1][:, None]),
            errors,
            "relative native sites",
        )
        times = _array(trace, "time_after_s", (n, t))
        if np.any(times[:, 0] <= 0) or np.any(times[:, 1:] <= times[:, :-1]):
            raise ValueError("native time_after_s must be positive and strictly increasing")
        common.update(
            opening=before[:, 0],
            donor=_array(trace, "goal_rad", (n, t, 12))[:, :, :6],
            times=times,
            left=start[0],
            right=start[1],
        )
    else:
        if (
            type(response) not in (int, float)
            or not math.isfinite(response)
            or not 0 < response <= 1
        ):
            raise ValueError("expected a kinematic response in (0, 1]")
        paired = _array(trace, "paired", (n, t, 12))
        after = _array(trace, "right_after", (n, t, 3))
        applied = _array(trace, "applied", (n, t, 3))
        _same(paired[:, :, 3:6] + response * applied, after, "declared response")
        _same(after[:, :-1], paired[:, 1:, 3:6], "kinematic state continuity")
        common.update(opening=paired[:, 0], donor=paired[:, :, :3])
    if model is not None:
        errors = _model_errors(trace, model, profile, response, right_translation)
    per_group = np.linalg.norm(errors, axis=2).reshape(n // 2, 2, t).mean(axis=(1, 2)) * 1000
    metrics = {
        "groups": n // 2,
        "episodes": n,
        "steps": n * t,
        "per_group_next_mean_mm": [
            {"group": int(g), "mm": float(v)} for g, v in zip(ids[::2], per_group, strict=True)
        ],
    }
    return common, metrics, float(per_group.mean())


def compare_trajectories(
    reference,
    control,
    *,
    response,
    model=None,
    donor_profile=None,
    right_translation=(0.0, -0.4, 0.0),
):
    """Return control minus reference in mm; callers bind the model and configuration files."""
    if (model is None) != (donor_profile is None):
        raise ValueError("provide the original model and complete donor profile together")
    if ("donor_profile" in reference) != ("donor_profile" in control):
        raise ValueError("inconsistent full donor profile presence")
    axes, a, mean_a = _original_run(reference, response, model, donor_profile, right_translation)
    other, b, mean_b = _original_run(control, response, model, donor_profile, right_translation)
    for key, value in axes.items():
        _same(value, other[key], key)
    return matched_group_errors(a, b) | {"reference_mean_mm": mean_a, "control_mean_mm": mean_b}
