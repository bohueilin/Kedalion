"""Reconstruct paired native forwards to distinguish label and exposure changes."""

import copy
import hashlib

import numpy as np
import pytest


def batch():
    rng = np.random.default_rng(294)
    q = rng.normal(size=(8, 12)).astype("f4")
    y = rng.normal(size=(8, 4, 12)).astype("f4")
    std = np.full(12, 2, np.float32)
    rows = [
        {
            "index": i,
            "episode_index": i // 4,
            "frame_index": i % 4,
            "action_is_pad": [False, False, False, True],
            "raw_observation_state": a.tolist(),
            "raw_target_sequence": b.tolist(),
        }
        for i, (a, b) in enumerate(zip(q, y, strict=True))
    ]

    def record(v):
        return {
            "dtype": "torch.float32",
            "shape": list(v.shape),
            "sha256": hashlib.sha256(v.tobytes()).hexdigest(),
        }

    im = record(np.ones(8, np.float32))

    def witness(a):
        tensors = {
            "action": record(a),
            "observation.state": record(q),
            "action_is_pad": im,
            "observation.images.virtual_top": im,
            "observation.images.virtual_wide_minus": im,
            "observation.images.virtual_wide_plus": im,
        }
        return {
            "rows": copy.deepcopy(rows),
            "forward_tensors": copy.deepcopy(tensors),
            "processed_tensors": copy.deepcopy(tensors),
            "events": [
                "preprocessor_returned",
                "update_enter",
                "forward_enter",
                "forward_return",
                "accelerated_step_enter",
                "adamw_step_enter",
                "adamw_step_return",
                "accelerated_step_return",
                "update_return",
            ],
            "runtime": {"num_workers": 0, "num_processes": 1, "device": "cpu"},
            "same_preprocessed_object_at_forward": True,
            "accelerate_step_was_skipped": False,
        }

    return (
        witness(y / (std + np.float32(1e-8))),
        witness((y - q[:, None]) / (std + np.float32(1e-8))),
        std,
    )


def test_checks_all_nonaction_bytes_and_reconstructs_issued_target():
    from kedalion.bringup.paired_native_residual_update import verify_update

    a, b, s = batch()
    got = verify_update(a, b, s, 1e-8)
    assert got["indices"] == list(range(8))
    assert (
        got["ordinary_scalar_targets"] == 8 * 4 * 12 and got["valid_scalar_targets"] == 8 * 3 * 12
    )
    assert got["matched_nonaction_tensors"] == 5


@pytest.mark.parametrize(
    "bad",
    [
        "anchor_swap",
        "target_as_absolute",
        "same_forged_target",
        "row_order",
        "unmatched_pixel",
        "masked_target",
        "skip",
        "short_batch",
        "missing_camera",
        "double_forward",
    ],
)
def test_forged_pair_or_changed_draw_is_refused(bad):
    from kedalion.bringup.paired_native_residual_update import verify_update

    a, b, s = batch()
    if bad == "anchor_swap":
        b["rows"][0]["raw_observation_state"] = b["rows"][1]["raw_observation_state"]
    elif bad == "target_as_absolute":
        b["forward_tensors"]["action"] = a["forward_tensors"]["action"]
        b["processed_tensors"]["action"] = a["forward_tensors"]["action"]
    elif bad == "same_forged_target":
        a["rows"][0]["raw_observation_state"][2] += 2
        b["rows"][0]["raw_observation_state"][2] += 2
    elif bad == "row_order":
        b["rows"].reverse()
    elif bad == "unmatched_pixel":
        b["forward_tensors"]["observation.images.virtual_top"]["sha256"] = "f" * 64
    elif bad == "masked_target":
        for item in (a, b):
            item["rows"][1]["raw_target_sequence"][-1][0] += 9
    elif bad == "skip":
        b["accelerate_step_was_skipped"] = True
    elif bad == "short_batch":
        a["rows"].pop()
        b["rows"].pop()
    elif bad == "missing_camera":
        for item in (a, b):
            for k in ("processed_tensors", "forward_tensors"):
                del item[k]["observation.images.virtual_top"]
    elif bad == "double_forward":
        a["events"].insert(3, "forward_enter")
        b["events"].insert(3, "forward_enter")
    with pytest.raises(ValueError):
        verify_update(a, b, s, 1e-8)
