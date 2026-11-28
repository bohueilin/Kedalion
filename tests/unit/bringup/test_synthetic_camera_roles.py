"""Camera identity permutations, numerical tolerances and distinct image/state controls."""

import numpy as np
import pytest

from kedalion.bringup.synthetic_act_heldout import KEYS


def capture():
    visual = ["a" * 64, "b" * 64, "c" * 64]
    tokens = np.arange(32, dtype=np.float32).reshape(8, 1, 4)
    pos = np.repeat(np.arange(8, dtype=np.float32)[:, None, None], 4, axis=2)
    return {
        "state_sha256": "d" * 64,
        "ordered_image_sha256": visual,
        "tokens": tokens,
        "positions": pos,
        "normalized": np.ones((4, 12), np.float32),
        "actions": np.ones((4, 12), np.float32),
    }


def permute(record, permutation):
    x = dict(record)
    x["ordered_image_sha256"] = [record["ordered_image_sha256"][j] for j in permutation]
    for k in ("tokens", "positions"):
        val = record[k]
        x[k] = np.concatenate([val[:2], *[val[2 + j * 2 : 4 + j * 2] for j in permutation]])
    return x


def test_six_permutations_and_separate_controls_keep_the_intended_objects():
    from kedalion.bringup.synthetic_camera_roles import conditions

    original = {k: np.full(3, i + 1, np.float32) for i, k in enumerate(KEYS)}
    other = np.arange(3, dtype=np.float32)
    opts = conditions(original, other)
    assert len(opts) == 10
    assert len([k for k in opts if k.startswith("perm_")]) == 6
    assert [id(opts["perm_201"][name]) for name in KEYS[1:]] == [
        id(original[KEYS[3]]),
        id(original[KEYS[1]]),
        id(original[KEYS[2]]),
    ]
    assert opts["duplicate_wide_minus"][KEYS[2]] is original[KEYS[1]]
    assert all(np.all(opts["black_images"][k] == 0) for k in KEYS[1:])
    assert opts["other_twin_state"][KEYS[0]] is other
    assert all(opts["other_twin_state"][k] is original[k] for k in KEYS[1:])
    assert all(
        opt[KEYS[0]] is original[KEYS[0]]
        for label, opt in opts.items()
        if label != "other_twin_state"
    )


def test_encoder_tokens_positions_and_named_inputs_permute_before_roundoff_comparison():
    from kedalion.bringup.synthetic_camera_roles import comparison

    a = capture()
    b = permute(a, (2, 0, 1))
    b["normalized"] = a["normalized"].copy()
    b["normalized"][0, 0] = np.nextafter(np.float32(1), np.float32(2))
    result = comparison("perm_201", a, b, list(KEYS[1:]), rtol=1.3e-6, atol=1e-5)
    assert result["ordered_images_changed"] and not result["state_changed"]
    assert result["token_block_permutation_exact"] and result["position_block_permutation_exact"]
    assert (
        not result["normalized"]["bitwise_equal"] and result["normalized"]["outside_tolerance"] == 0
    )
    assert result["normalized"]["scalars"] == 48
    assert result["actions_max_abs_by_motor"]["left_shoulder_pan.pos"] == 0


@pytest.mark.parametrize(
    "changed",
    [
        "token",
        "position",
        "order",
        "state",
        "nonfinite",
        "absent_token",
        "control_state",
        "changed_fixed_images",
    ],
)
def test_missing_or_wrong_transform_is_explicit(changed):
    from kedalion.bringup.synthetic_camera_roles import comparison

    a = capture()
    b = permute(a, (2, 0, 1))
    label = "perm_201"
    if changed == "token":
        b["tokens"][2, 0, 0] += 1
    if changed == "position":
        b["positions"][0, 0, 0] += 0.25
    if changed == "order":
        b["ordered_image_sha256"].reverse()
    if changed == "state":
        b["state_sha256"] = "e" * 64
    if changed == "nonfinite":
        b["normalized"] = b["normalized"].copy()
        b["normalized"][0, 0] = np.nan
    if changed == "absent_token":
        b["tokens"] = b["tokens"][:-1]
    if changed == "control_state":
        label = "black_images"
        b["state_sha256"] = "f" * 64
    if changed == "changed_fixed_images":
        label = "other_twin_state"
    with pytest.raises(ValueError):
        comparison(label, a, b, list(KEYS[1:]), rtol=1.3e-6, atol=1e-5)


def test_changed_or_indistinguishable_image_set_is_measured_separately():
    from kedalion.bringup.synthetic_camera_roles import comparison

    a = capture()
    b = dict(a)
    b["ordered_image_sha256"] = ["f" * 64] * 3
    b["normalized"] = np.ones((4, 12), np.float32) * 2
    positive = comparison("black_images", a, b, list(KEYS[1:]), rtol=1.3e-6, atol=1e-5)
    assert positive["image_set_changed"] and not positive["state_changed"]
    assert (
        positive["normalized"]["outside_tolerance"] == 48
        and positive["token_block_permutation_exact"] is None
    )
    a["ordered_image_sha256"] = ["a" * 64] * 3
    b = permute(a, (2, 1, 0))
    tied = comparison("perm_210", a, b, list(KEYS[1:]), rtol=1.3e-6, atol=1e-5)
    assert not tied["ordered_images_changed"] and not tied["image_set_changed"]
