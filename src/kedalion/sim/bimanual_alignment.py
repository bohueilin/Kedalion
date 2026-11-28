"""Information available to the receiver in a generated two-arm pose pair."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

import mujoco
import numpy as np

from kedalion.sim.model import MOTORS


@dataclass
class PosePair:
    group_id: int
    donor: np.ndarray
    receiver: np.ndarray
    target: np.ndarray


def _joints(model, prefix):
    joints = [model.joint(prefix + motor) for motor in MOTORS]
    return (
        [int(joint.qposadr[0]) for joint in joints],
        np.array([joint.range for joint in joints]),
    )


def _groups(ids):
    ids = tuple(ids)
    if not ids or any(type(i) is not int or i < 0 for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("expected distinct nonnegative integer group IDs")
    return ids


def alignment_pairs(model, group_ids, *, seed_base):
    """Generate twin donor pans around the model midpoint at an identical receiving posture.

    Each pose is in named MJCF joint coordinates. This is a kinematic experiment.
    """
    ids = _groups(group_ids)
    data = mujoco.MjData(model)
    left, left_range = _joints(model, "left_")
    right, right_range = _joints(model, "right_")
    result = []
    for group_id in ids:
        rng = np.random.default_rng(seed_base + group_id)
        pairs = []
        for bounds in (left_range, right_range):
            mid = bounds.mean(axis=1)
            half_width = np.ptp(bounds, axis=1) / 4
            pairs.append(rng.uniform(mid - half_width, mid + half_width))
        donor = np.stack((pairs[0], pairs[0]))
        receiver = pairs[1]
        donor[:, 0] = left_range[0].mean() + np.array([-1, 1]) * np.ptp(left_range[0]) / 8
        data.qpos[right] = receiver
        displacement = []
        for alternative in donor:
            data.qpos[left] = alternative
            mujoco.mj_forward(model, data)
            displacement.append(
                data.site("left_gripperframe").xpos - data.site("right_gripperframe").xpos
            )
        result.append(PosePair(group_id, donor, receiver, np.array(displacement)))
    return result


def independent_displacement(single_model, donor, receiver, right_translation):
    """Reconstruct the same zero-yaw fixture using two single-arm FK passes."""
    data = mujoco.MjData(single_model)
    addresses, _ = _joints(single_model, "")
    sites = []
    for pose in (donor, receiver):
        data.qpos[addresses] = pose
        mujoco.mj_forward(single_model, data)
        sites.append(data.site("gripperframe").xpos.copy())
    return sites[0] - (sites[1] + np.asarray(right_translation))


def ambiguity(truth):
    """Exact best common prediction for two equally weighted, indistinguishable inputs."""
    truth = np.asarray(truth, dtype=np.float64)
    if (
        truth.ndim != 3
        or truth.shape[1:] != (2, 3)
        or not len(truth)
        or not np.isfinite(truth).all()
    ):
        raise ValueError("expected finite pairs of three-coordinate targets")
    half_span = 500 * np.linalg.norm(truth[:, 0] - truth[:, 1], axis=1)
    return {
        "half_separation_mm": half_span.tolist(),
        "receiver_only_mean_euclidean_floor_mm": float(half_span.mean()),
        "receiver_only_rms_euclidean_floor_mm": float(np.sqrt(np.mean(half_span**2))),
        "swapped_donor_mean_euclidean_mm": float(2 * half_span.mean()),
    }


def _arrays(groups):
    _groups(g.group_id for g in groups)
    right = np.repeat(np.stack([g.receiver for g in groups]), 2, axis=0)
    left = np.concatenate([g.donor for g in groups])
    truth = np.stack([g.target for g in groups])
    if (
        right.shape != (len(groups) * 2, 6)
        or left.shape != right.shape
        or truth.shape != (len(groups), 2, 3)
        or not all(np.isfinite(x).all() for x in (left, right, truth))
    ):
        raise ValueError("expected six named model coordinates per arm and paired finite XYZ")
    return right, left, truth


def _features(receiver, donor, mode):
    joints = receiver if mode == "receiver_affine" else np.column_stack([receiver, donor])
    columns = [np.ones(len(joints)), joints]
    if mode == "paired_quadratic":
        i, j = np.triu_indices(joints.shape[1])
        columns.append(joints[:, i] * joints[:, j])
    return np.column_stack(columns)


def fit_and_score(training, held_out):
    """Fit three predetermined baselines and score absolute XYZ errors by whole held-out pair."""
    train_r, train_l, train_target = _arrays(training)
    test_r, test_l, test_target = _arrays(held_out)
    if {g.group_id for g in training} & {g.group_id for g in held_out}:
        raise ValueError("a group appears in both training and held-out sources")
    predictors = {}
    for mode in ("receiver_affine", "paired_affine", "paired_quadratic"):
        x = _features(train_r, train_l, mode)
        coefficients, _, rank, _ = np.linalg.lstsq(x, train_target.reshape(-1, 3), rcond=None)
        predicted = (_features(test_r, test_l, mode) @ coefficients).reshape(test_target.shape)
        difference = 1000 * (predicted - test_target)
        norm = np.linalg.norm(difference, axis=2)
        predictors[mode] = {
            "columns": x.shape[1],
            "fit_rank": int(rank),
            "coefficients_sha256": hashlib.sha256(coefficients.astype("<f8").tobytes()).hexdigest(),
            "mean_euclidean_mm": float(norm.mean()),
            "rms_euclidean_mm": float(np.sqrt(np.mean(norm**2))),
            "per_axis_mae_mm": np.mean(np.abs(difference), axis=(0, 1)).tolist(),
            "by_group": [
                {"group_id": g.group_id, "error_mm": error.tolist(), "prediction_m": y.tolist()}
                for g, error, y in zip(held_out, norm, predicted, strict=True)
            ],
        }
    return {
        "train_groups": len(training),
        "held_out_groups": len(held_out),
        "held_out_examples": 2 * len(held_out),
        "ambiguity": ambiguity(test_target),
        "predictors": predictors,
    }
