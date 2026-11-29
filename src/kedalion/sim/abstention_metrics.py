"""Score observed card decisions, proposed and executed increments, and signed feedback paths."""

import numpy as np

from kedalion.stats import wilson_interval

_TAGS = ("follow", "mirror", "blank", "malformed", "missing")


def _groups(trace):
    group = np.asarray(trace["group"])
    direction = np.asarray(trace["direction"])
    if group.ndim != 1 or not len(group) or len(group) % 2 or group.dtype.kind not in "iu":
        raise ValueError("expected complete integer original-start pairs")
    ids = group[::2]
    if (
        len(np.unique(ids)) != len(ids)
        or not np.array_equal(group, np.repeat(ids, 2))
        or not np.array_equal(direction, np.tile([-1, 1], len(ids)))
    ):
        raise ValueError("each original start needs both donor directions in order")
    return ids


def _stack(pair, key, shape, finite=True):
    arrays = [np.asarray(t[key]) for t in pair]
    if any(a.shape != shape for a in arrays):
        raise ValueError(f"invalid {key} shape, expected {shape}")
    data = np.stack(arrays)
    if finite and not np.isfinite(data).all():
        raise ValueError(f"nonfinite {key}")
    return data


def summarize_cell(positive_trace, negative_trace):
    """Weight each original start equally, retaining both directions and both tasks."""
    pair = (positive_trace, negative_trace)
    groups = _groups(positive_trace)
    if not np.array_equal(groups, _groups(negative_trace)):
        raise ValueError("opposing tasks must have the same ordered starting groups")
    n = 2 * len(groups)
    sample = np.asarray(positive_trace["issued_deg"])
    if sample.ndim != 3 or sample.shape[1] < 2:
        raise ValueError("each trajectory needs an opening hold and a first action")
    ticks = sample.shape[1]
    shape = (n, ticks, 3)
    issued = _stack(pair, "issued_deg", shape)
    executed = _stack(pair, "executed_deg", shape)
    targets = _stack(pair, "target_deg", (n, 3))
    raw = _stack(pair, "raw_deg", shape, finite=False)[:, :, 1:]
    observed = np.isfinite(raw).all(axis=-1)
    decision = _stack(pair, "decision", (n,), finite=False)
    present = _stack(pair, "present", (n,), finite=False)
    if present.dtype != np.bool_:
        raise ValueError("presence must be boolean")
    if not np.isin(decision, _TAGS).all() or not np.array_equal(present, decision != "missing"):
        raise ValueError("unexpected decision or disagreement with observation presence")
    if not (observed | np.isnan(raw).all(axis=-1)).all() or observed[~present].any():
        raise ValueError("raw proposal must be a finite vector or absent; missing images have none")
    admitted = np.isin(decision, ("follow", "mirror"))
    clips = _stack(pair, "clipped", shape)
    if clips.dtype != np.bool_:
        raise ValueError("clipping mask must be boolean")
    offset = _stack(pair, "receiver_offset_m", shape)
    errors = _stack(pair, "next_error_m", shape)

    first = np.abs(issued[:, :, 1] - targets).mean(axis=-1)
    per_group_first = first.reshape(2, len(groups), 2).mean(axis=(0, 2))
    trajectory = np.linalg.norm(errors, axis=-1) * 1000
    per_group_path = trajectory.reshape(2, len(groups), 2, ticks).mean(axis=(0, 2, 3))
    coverage = admitted.reshape(2, len(groups), 2)
    fully_admitted = int(coverage.all(axis=(0, 2)).sum())
    fully_declined = int((~coverage).all(axis=(0, 2)).sum())
    movement = np.any(executed != 0, axis=-1)
    return {
        "groups": groups.tolist(),
        "ticks_per_trajectory": ticks,
        "presentations": int(decision.size),
        "decision_counts": {tag: int(np.sum(decision == tag)) for tag in _TAGS},
        "accepted_presentations": int(admitted.sum()),
        "declined_presentations": int((~admitted).sum()),
        "all_accepted_groups": fully_admitted,
        "all_declined_groups": fully_declined,
        "all_accepted_wilson95": list(wilson_interval(fully_admitted, len(groups))),
        "all_declined_wilson95": list(wilson_interval(fully_declined, len(groups))),
        "first_mae_deg": float(per_group_first.mean()),
        "conditional_first_mae_deg": float(first[admitted].mean()) if admitted.any() else None,
        "first_by_group_deg": per_group_first.tolist(),
        "trajectory_mm": float(per_group_path.mean()),
        "trajectory_by_group_mm": per_group_path.tolist(),
        "max_receiver_displacement_mm": float(np.linalg.norm(offset, axis=-1).max() * 1000),
        "raw_proposals": int(observed.sum()),
        "raw_peak_deg": float(np.abs(raw[observed]).max()) if observed.any() else None,
        "raw_nonzero_commands": int(np.any(raw[observed] != 0, axis=-1).sum()),
        "issued_nonzero_commands": int(np.any(issued[:, :, 1:] != 0, axis=-1).sum()),
        "executed_nonzero_commands": int(movement[:, :, 1:].sum()),
        "stationary_trajectories": int((~movement.any(axis=-1)).sum()),
        "clipped_ticks": int(clips.any(axis=-1).sum()),
        "output_commands": int(decision.size * (ticks - 1)),
    }


def compare_cells(a, b):
    """Return A minus B with both signs, tasks and all ticks kept within each bootstrap unit."""
    ids = a["groups"]
    if not len(ids) or len(set(ids)) != len(ids) or not np.array_equal(ids, b["groups"]):
        raise ValueError("need matching original starts in the same order")
    draws = np.random.default_rng(1198).integers(len(ids), size=(5000, len(ids)))
    result = {}
    for metric, name in [
        ("first_by_group_deg", "first_mae_deg"),
        ("trajectory_by_group_mm", "trajectory_mm"),
    ]:
        x, y = np.asarray(a[metric]), np.asarray(b[metric])
        if x.shape != (len(ids),) or y.shape != x.shape:
            raise ValueError("need one result per original start")
        diff = x - y
        if not np.isfinite(diff).all():
            raise ValueError("nonfinite contrast")
        result[name] = {
            "mean": float(diff.mean()),
            "interval": np.quantile(diff[draws].mean(axis=1), [0.025, 0.975]).tolist(),
            "per_group": diff.tolist(),
            "lower_groups": int((diff < 0).sum()),
            "tied_groups": int((diff == 0).sum()),
        }
    return result
