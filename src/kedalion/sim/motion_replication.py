"""Frozen source, population and group comparisons for generated relative-motion replication."""

from hashlib import sha256

import numpy as np

TRAINING_SOURCE_SHA = "fd5ad416fd254490cf4ab5ccd8e36d570b98d839b3b59f3b43336ff478ba38de"


def action_map():
    return {
        "axes": ["shoulder_pan", "shoulder_lift", "elbow_flex"],
        "arm": "receiver",
        "control": "increment",
        "units": "model_radians",
        "horizon": 0,
    }


def check_inputs(source_sha, mapping):
    if source_sha != TRAINING_SOURCE_SHA:
        raise ValueError("replication requires original training source v2")
    if mapping != action_map() or type(mapping["horizon"]) is not int:
        raise ValueError("replication action mapping differs from the original model contract")


def fresh_groups(chunk):
    """Return a full 64-episode batch at the original native inference batch width."""
    if type(chunk) is not int or not 0 <= chunk < 8:
        raise ValueError("choose one of the eight predeclared fresh chunks")
    start = 128 + 32 * chunk
    return list(range(start, start + 32))


def check_chunk(chunk, group, direction):
    group, direction = np.asarray(group), np.asarray(direction)
    if (
        group.dtype.kind not in "iu"
        or direction.dtype.kind not in "iu"
        or not np.array_equal(group, np.repeat(fresh_groups(chunk), 2))
        or not np.array_equal(direction, np.tile([-1, 1], 32))
    ):
        raise ValueError("replication requires the complete ordered fresh twin identities")


def paired_contrast(left, right, population):
    """Estimate a signed contrast on complete twin groups from one eligible population."""
    if population not in ("original", "fresh"):
        raise ValueError("choose original or fresh population")
    ids = list(range(96, 128) if population == "original" else range(128, 384))
    if any([row["group"] for row in rows] != ids for rows in (left, right)):
        raise ValueError("group order or membership differs from the predeclared population")
    delta = np.array([a["mm"] - b["mm"] for a, b in zip(left, right, strict=True)])
    if delta.shape != (len(ids),) or not np.isfinite(delta).all():
        raise ValueError("expected one finite difference per group")
    # Resampling follows the prior generated actuator study's predeclared paired analysis.
    draw = np.random.Generator(np.random.PCG64(1198)).integers(
        0, len(ids), size=(5000, len(ids)), dtype=np.int64
    )
    means = delta[draw].mean(axis=1)
    return {
        "groups": ids,
        "group_delta_mm": delta.tolist(),
        "mean_delta_mm": float(delta.mean()),
        "interval_95_mm": np.quantile(means, [0.025, 0.975]).tolist(),
        "lower_equal_higher": [
            int((delta < 0).sum()),
            int((delta == 0).sum()),
            int((delta > 0).sum()),
        ],
        "draw_sha256": sha256(draw.tobytes()).hexdigest(),
    }
