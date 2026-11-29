"""Independent clips with the same visual past support a matched suffix counterfactual."""

import numpy as np
import pytest


def test_native_pixels_are_compared_only_after_asserting_common_original_prefix():
    from kedalion.bringup.pixel_prefix_contrasts import compare_prefix

    raw = np.full((4, 3, 6, 8, 3), 31, np.uint8)
    a, b = raw.copy(), raw.copy()
    a[0, 1, 0, 0, 2] = 32
    b[2, 0, 0, 1, 1] = 29
    r = compare_prefix(raw, raw.copy(), a, b)
    assert r["changed_channel_count"] == [[0, 1, 0], [0, 0, 0], [1, 0, 0], [0, 0, 0]]
    assert r["max_abs_channel_change"][2] == [2, 0, 0]
    assert r["mean_abs_channel_change"][0][1] == pytest.approx(1 / (6 * 8 * 3))
    for ix in (0, 1):
        obs = [raw.copy(), raw.copy()]
        obs[ix][3, 2, 1, 0, 1] = 54
        with pytest.raises(ValueError, match="raw"):
            compare_prefix(*obs, a, b)


def test_cell_features_preserve_view_and_signed_channel_order():
    from kedalion.bringup.pixel_prefix_contrasts import cell_features

    raw = np.zeros((2, 3, 48, 64, 3), np.int16)
    raw[0, 2, :8, 8:16, 1] = -3
    flat = cell_features(raw)
    assert flat.shape == (2, 3 * 6 * 8 * 3)
    structured = flat.reshape(2, 3, 6, 8, 3)
    assert structured[0, 2, 0, 1, 1] == -3 and np.count_nonzero(structured) == 1
    with pytest.raises(ValueError):
        cell_features(raw[:, :, :, :-1])


def test_probe_training_stays_local_to_original_groups_and_scores_ties():
    from kedalion.bringup.pixel_prefix_contrasts import fit_probe, rank_summary

    x = np.array([[-2, 3], [2, 3], [-3, 6], [3, 6], [-5, 1], [5, 1]], dtype=float)
    fit = fit_probe(x)
    z = np.array([[-2, 6], [2, 6], [7, 4], [7, 4], [5, 3], [-5, 3]], float)
    scores = (z - fit["mean"]) / fit["scale"] @ fit["weight"] + fit["intercept"]
    summary = rank_summary(scores)
    assert summary["better"] == summary["tie"] == summary["worse"] == 1
    assert summary["within_pair_accuracy"] == 0.5
    assert summary["group_count"] == 3
    raw_ties = rank_summary(np.zeros(8))
    assert raw_ties["within_pair_accuracy"] == raw_ties["episode_accuracy"] == 0.5
    assert raw_ties["one_sided_group_flip_p"] == 1
    assert raw_ties["paired_interval"] == [0.5, 0.5]


@pytest.mark.parametrize("invalid", ["odd", "empty", "nonfinite"])
def test_invalid_twin_scores_refuse(invalid):
    from kedalion.bringup.pixel_prefix_contrasts import rank_summary

    v = {"odd": [1, 2, 3], "empty": [], "nonfinite": [0, np.nan]}[invalid]
    with pytest.raises(ValueError):
        rank_summary(v)
