"""Reconstruct matched generated ACT updates across absolute and issue-anchor labels."""

import hashlib

import numpy as np

from kedalion.bringup.synthetic_act_heldout import KEYS


def verify_update(absolute, residual, std, eps):
    """Compare actual forward inputs, including padded labels and all available nonaction fields."""
    rows = absolute["rows"]
    expected_events = [
        "preprocessor_returned",
        "update_enter",
        "forward_enter",
        "forward_return",
        "accelerated_step_enter",
        "adamw_step_enter",
        "adamw_step_return",
        "accelerated_step_return",
        "update_return",
    ]
    if len(rows) != 8 or rows != residual["rows"]:
        raise ValueError("paired original batch or source rows differ")
    for w in (absolute, residual):
        if (
            w["events"] != expected_events
            or w["runtime"] != {"num_workers": 0, "num_processes": 1, "device": "cpu"}
            or w["accelerate_step_was_skipped"] is not False
            or w["same_preprocessed_object_at_forward"] is not True
            or w["forward_tensors"] != w["processed_tensors"]
        ):
            raise ValueError("one native forward and completed CPU AdamW step are required")
    left, right = (w["forward_tensors"] for w in (absolute, residual))
    if (
        left.keys() != right.keys()
        or not {*KEYS, "action", "action_is_pad"} <= left.keys()
        or any(left[k] != right[k] for k in left if k != "action")
    ):
        raise ValueError("nonaction forward inputs differ or a required camera is missing")
    q = np.asarray([r["raw_observation_state"] for r in rows], dtype=np.float32)
    y = np.asarray([r["raw_target_sequence"] for r in rows], dtype=np.float32)
    pads = np.asarray([r["action_is_pad"] for r in rows])
    scale = np.asarray(std)
    if (
        q.shape != (8, 12)
        or y.shape != (8, 4, 12)
        or pads.shape != (8, 4)
        or pads.dtype != np.bool_
        or scale.shape != (12,)
        or scale.dtype != np.float32
        or not np.isfinite(eps)
        or eps <= 0
        or not np.isfinite(scale).all()
        or np.any(scale < 0)
    ):
        raise ValueError("incorrect raw anchor, labels, padding or native scale")
    # Reconstruct separately from the training encoder, using its original native coordinate types.
    target = (y - q[:, np.newaxis]) / (scale + np.float32(eps))
    expected = {
        "dtype": "torch.float32",
        "shape": [8, 4, 12],
        "sha256": hashlib.sha256(target.tobytes()).hexdigest(),
    }
    if not np.isfinite(target).all() or expected != right["action"]:
        raise ValueError("residual target does not match original source anchors and labels")
    return {
        "indices": [r["index"] for r in rows],
        "matched_nonaction_tensors": len(left) - 1,
        "ordinary_scalar_targets": target.size,
        "valid_scalar_targets": int((~pads).sum()) * target.shape[-1],
    }
