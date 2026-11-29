"""Add genuinely new signed model trajectories while preserving historical source row IDs."""

from __future__ import annotations

import numpy as np


def extend_source(original, tail, *, training_groups):
    """Append a dense tail indexed by 2 * group + sign index; new groups stay held out."""
    if not {"group", "direction", "train_mask"}.issubset(
        original
    ) or tail.keys() != original.keys() - {"train_mask"}:
        raise ValueError("original and new generated trajectory fields differ")
    split = original["train_mask"]
    if (
        type(training_groups) is not int
        or training_groups < 1
        or split.dtype != np.bool_
        or split.shape != original["group"].shape
        or not np.array_equal(split, original["group"] < training_groups)
        or split.all()
        or not split.any()
    ):
        raise ValueError("historical training membership differs")
    offset = 0
    for source in (original, tail):
        group, direction = (source[k] for k in ("group", "direction"))
        if (
            group.ndim != 1
            or group.dtype.kind not in "iu"
            or group.size == 0
            or group.size % 2
            or direction.dtype.kind != "i"
            or not np.array_equal(group, np.arange(offset, offset + group.size) // 2)
            or not np.array_equal(direction, np.tile([-1, 1], group.size // 2))
        ):
            raise ValueError("invalid dense source group, twin direction or episode identity")
        offset += group.size
    merged = {}
    for name, prior in original.items():
        extra = np.zeros(len(tail["group"]), np.bool_) if name == "train_mask" else tail[name]
        if (
            prior.dtype != extra.dtype
            or prior.shape[1:] != extra.shape[1:]
            or prior.shape[0] != len(original["group"])
            or extra.shape[0] != len(tail["group"])
        ):
            raise ValueError(f"source array dtype, width or source episode count differs: {name}")
        merged[name] = np.concatenate([prior, extra], axis=0)
    return merged
