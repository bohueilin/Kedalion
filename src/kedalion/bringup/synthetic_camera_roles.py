"""Compare the native ACT encoder inputs and actions under paired virtual-view interventions."""

from __future__ import annotations

from itertools import permutations

import numpy as np

from kedalion.bringup.synthetic_act_heldout import KEYS, ORDER, heldout_inputs
from kedalion.bringup.update_journal import _digest

VIEWS = KEYS[1:]


def _need(ok, msg):
    if not ok:
        raise ValueError(msg)


def conditions(item, other_state):
    """Build interventions on observation keys alone, prior to the actual preprocessor."""
    original = heldout_inputs(item, swap=False)
    cases = {}
    for perm in permutations(range(len(VIEWS))):
        label = "perm_" + "".join(str(j) for j in perm)
        cases[label] = original | {
            dest: original[VIEWS[j]] for dest, j in zip(VIEWS, perm, strict=True)
        }
    cases["repeat"] = dict(original)
    cases["duplicate_wide_minus"] = original | {VIEWS[1]: original[VIEWS[0]]}
    cases["black_images"] = original | {k: original[k] * 0 for k in VIEWS}
    cases["other_twin_state"] = original | {KEYS[0]: other_state}
    return cases


def _numerics(a, b, rtol, atol):
    _need(
        a.dtype == b.dtype == np.float32
        and a.shape == b.shape
        and a.ndim == 2
        and a.shape[1] == 12
        and np.isfinite(a).all()
        and np.isfinite(b).all(),
        "invalid native action tensor dimensions or values",
    )
    # Compare in float64 so subtracting stored float32 values does not hide a difference.
    delta = np.abs(b.astype(np.float64) - a.astype(np.float64))
    return {
        "bitwise_equal": a.tobytes() == b.tobytes(),
        "scalars": a.size,
        "max_abs": float(delta.max()),
        "mean_abs": float(delta.mean()),
        "outside_tolerance": int(
            np.count_nonzero(delta > atol + rtol * np.abs(a.astype(np.float64)))
        ),
    }, delta


def comparison(label, reference, trial, order, *, rtol, atol):
    _need(
        len(order) == 3
        and set(order) == set(VIEWS)
        and all(np.isfinite(k) and k >= 0 for k in (rtol, atol)),
        "invalid camera order or numeric tolerance",
    )
    before, after = (row["ordered_image_sha256"] for row in (reference, trial))
    _need(
        all(len(v) == len(order) and all(_digest(k) for k in v) for v in (before, after))
        and all(_digest(row["state_sha256"]) for row in (reference, trial)),
        "missing native observation tensor digest",
    )
    state_changed = reference["state_sha256"] != trial["state_sha256"]
    equal_tokens = equal_positions = None
    if label != "other_twin_state":
        _need(not state_changed, "fixed robot state changed")
    if label.startswith("perm_") or label == "repeat":
        digits = label.removeprefix("perm_") if label != "repeat" else "012"
        _need(len(digits) == 3 and set(digits) == set("012"), "unsupported camera permutation")
        source = {dst: VIEWS[int(num)] for dst, num in zip(VIEWS, digits, strict=True)}
        route = [order.index(source[dst]) for dst in order]
        _need(
            after == [before[j] for j in route],
            "actual inner image list differs from declared camera mapping",
        )
        shapes = []
        # Native ACT here has one latent token and one current robot-state token, then
        # equal-sized image blocks. Both the feature and positional tensors must permute.
        for key in ("tokens", "positions"):
            a, b = reference[key], trial[key]
            _need(
                a.shape == b.shape
                and a.ndim == 3
                and a.shape[1] == 1
                and a.shape[0] > 2
                and (a.shape[0] - 2) % 3 == 0
                and a.dtype == b.dtype == np.float32
                and np.isfinite(a).all()
                and np.isfinite(b).all(),
                "invalid native encoder token evidence",
            )
            block = (a.shape[0] - 2) // 3
            expected = np.concatenate(
                [a[:2], *[a[2 + j * block : 2 + (j + 1) * block] for j in route]]
            )
            _need(
                expected.tobytes() == b.tobytes(),
                f"encoder {key} did not exactly permute by source",
            )
            shapes.append(a.shape)
        _need(shapes[0] == shapes[1], "encoder token/position shape mismatch")
        equal_tokens = equal_positions = True
    elif label == "other_twin_state":
        _need(after == before, "fixed image tensors changed during state intervention")
    elif label == "duplicate_wide_minus":
        minus, plus = (order.index(k) for k in VIEWS[:2])
        expected = list(before)
        expected[plus] = before[minus]
        _need(after == expected, "duplicate control did not substitute the named image")
    elif label == "black_images":
        _need(len(set(after)) == 1, "common black RGB did not produce identical image tensors")
    else:
        raise ValueError("unknown camera intervention")
    normalized, _ = _numerics(reference["normalized"], trial["normalized"], rtol, atol)
    _, in_units = _numerics(reference["actions"], trial["actions"], rtol, atol)
    return {
        "state_changed": state_changed,
        "ordered_images_changed": after != before,
        "image_set_changed": sorted(before) != sorted(after),
        "token_block_permutation_exact": equal_tokens,
        "position_block_permutation_exact": equal_positions,
        "normalized": normalized,
        "actions_max_abs_by_motor": dict(zip(ORDER, in_units.max(axis=0).tolist(), strict=True)),
    }
