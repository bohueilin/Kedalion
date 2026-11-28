"""Reconcile all five configured feature tensors and the padding mask with original frames."""

import hashlib

import numpy as np
import pytest

CAMS = tuple(
    "observation.images." + x for x in ("virtual_wide_minus", "virtual_wide_plus", "virtual_top")
)


def example():
    from kedalion.bringup.synthetic_act_forward import MEAN, STD

    originals = {
        i: {
            "observation.state": np.arange(i, i + 12).tolist(),
            "action": np.arange(3 * i, 3 * i + 12).tolist(),
        }
        for i in range(3)
    }
    stats = {
        k: {"mean": np.arange(12).tolist(), "std": np.array([1, 2, 3] * 4).tolist()}
        for k in ("observation.state", "action")
    }
    rgb = {
        i: {k: np.full((4, 8, 3), 13 + 22 * i + c * 17, np.uint8) for c, k in enumerate(CAMS)}
        for i in originals
    }
    eps = np.float32(1e-8)
    batch = [
        {"index": 1, "target_global_ids": [1, 2, 2], "action_is_pad": [False, False, True]},
        {"index": 2, "target_global_ids": [2, 2, 2], "action_is_pad": [False, True, True]},
    ]
    tensors = {}

    def put(k, arr):
        tensors[k] = {
            "sha256": hashlib.sha256(arr.tobytes()).hexdigest(),
            "shape": list(arr.shape),
            "dtype": "torch.bool" if arr.dtype == bool else "torch.float32",
        }

    for k in stats:
        vals = (
            [[originals[i][k] for i in r["target_global_ids"]] for r in batch]
            if k == "action"
            else [originals[r["index"]][k] for r in batch]
        )
        put(
            k,
            (np.array(vals, np.float32) - np.array(stats[k]["mean"], np.float32))
            / (np.array(stats[k]["std"], np.float32) + eps),
        )
    put("action_is_pad", np.array([r["action_is_pad"] for r in batch], bool))
    for k in CAMS:
        vals = np.stack([rgb[r["index"]][k].transpose(2, 0, 1) for r in batch]).astype(np.float32)
        put(k, (vals / np.float32(255) - MEAN) / (STD + eps))
    return batch, originals, stats, rgb, eps, tensors


def test_original_target_padding_and_virtual_pixels_match_at_forward():
    from kedalion.bringup.synthetic_act_forward import compare_batch

    result = compare_batch(*example())
    assert set(result) == {"observation.state", "action", "action_is_pad", *CAMS}
    assert all(x["matches"] for x in result.values())
    assert result["action"]["shape"] == [2, 3, 12] and result[CAMS[0]]["shape"] == [2, 3, 4, 8]


@pytest.mark.parametrize(
    "mut", ["mask", "motion", "swapped_camera", "wrong_shape", "stored_hash", "dtype"]
)
def test_forward_changes_are_localized(mut):
    from kedalion.bringup.synthetic_act_forward import compare_batch

    batch, original, stats, rgb, eps, obs = example()
    key = {
        "mask": "action_is_pad",
        "motion": "action",
        "swapped_camera": CAMS[0],
        "wrong_shape": CAMS[1],
        "stored_hash": CAMS[2],
        "dtype": "observation.state",
    }[mut]
    if mut == "mask":
        batch[0]["action_is_pad"][-1] = False
    if mut == "motion":
        original[2]["action"][0] += 1
    if mut == "swapped_camera":
        rgb[1][CAMS[0]] = rgb[1][CAMS[1]]
    if mut == "wrong_shape":
        obs[key]["shape"] = [2, 4, 8, 3]
    if mut == "stored_hash":
        obs[key]["sha256"] = "a" * 64
    if mut == "dtype":
        obs[key]["dtype"] = "torch.float16"
    r = compare_batch(batch, original, stats, rgb, eps, obs)
    assert [k for k, v in r.items() if not v["matches"]] == [key]


def test_saved_processor_values_checked_as_independent_source():
    from kedalion.bringup.synthetic_act_forward import MEAN, STD, compare_saved

    _, _, stats, _, _, _ = example()
    saved = {
        k + "." + n: np.array(v, dtype=np.float32)
        for k, attr in stats.items()
        for n, v in attr.items()
    }
    for cam in CAMS:
        saved[cam + ".mean"] = MEAN.copy()
        saved[cam + ".std"] = STD.copy()
    assert compare_saved(saved, stats) == 10
    saved[CAMS[0] + ".mean"][0] = 0.5
    with pytest.raises(ValueError, match="saved processor"):
        compare_saved(saved, stats)


def test_heldout_images_or_auxiliary_columns_are_not_configured_inputs():
    from kedalion.bringup.synthetic_act_forward import checked_inputs

    image = {"type": "VISUAL", "shape": [3, 4, 8]}
    features = {k: image for k in CAMS} | {"observation.state": {"type": "STATE", "shape": [12]}}
    cfg = {
        "type": "act",
        "device": "cpu",
        "input_features": features,
        "output_features": {"action": {"type": "ACTION", "shape": [12]}},
        "n_obs_steps": 1,
        "use_vae": False,
        "chunk_size": 3,
    }
    data = {
        "repo_id": "local-fixture/pilot-virtual-train",
        "episodes": [0, 1],
        "return_uint8": False,
        "video_backend": "pyav",
        "streaming": False,
        "use_imagenet_stats": True,
        "image_transforms": {"enable": False},
    }
    train = {"policy": cfg, "dataset": data, "rename_map": {}, "batch_size": 2, "num_workers": 0}
    cohort = {
        "training": {"repo_id": data["repo_id"]},
        "selected_episode_ids": [0, 1],
        "camera_keys": list(CAMS),
    }
    ctx = {"chunk_size": 3, "batch_size": 2, "selected_episodes": [0, 1]}
    assert checked_inputs(train, cohort, ctx) == features
    cfg["input_features"] = features | {
        "simulation.proposed_action": {"type": "STATE", "shape": [12]}
    }
    with pytest.raises(ValueError, match="configured input"):
        checked_inputs(train, cohort, ctx)
    cfg["input_features"] = features
    data["repo_id"] = "local-fixture/pilot-virtual-held-out"
    with pytest.raises(ValueError, match="training split"):
        checked_inputs(train, cohort, ctx)
