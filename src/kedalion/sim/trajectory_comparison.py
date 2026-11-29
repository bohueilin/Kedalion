"""Join original relative-motion trajectories by observed start, donor forcing and clock."""

import math

import numpy as np

from kedalion.sim.imitation_group_contrast import matched_group_errors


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


def _original_run(trace, response):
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
        common.update(
            opening=before[:, 0],
            donor=_array(trace, "goal_rad", (n, t, 12))[:, :, :6],
            times=_array(trace, "time_after_s", (n, t)),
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


def compare_trajectories(reference, control, *, response):
    """Return control minus reference in mm; callers bind the model and configuration files."""
    axes, a, mean_a = _original_run(reference, response)
    other, b, mean_b = _original_run(control, response)
    for key, value in axes.items():
        _same(value, other[key], key)
    return matched_group_errors(a, b) | {"reference_mean_mm": mean_a, "control_mean_mm": mean_b}
