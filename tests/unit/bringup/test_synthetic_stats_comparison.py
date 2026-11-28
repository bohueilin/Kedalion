"""Causal numerical controls keep original training frames and raw forecast populations paired."""

import copy

import numpy as np
import pytest

from kedalion.bringup.update_normalization import _expected, _scale
from tests.unit.bringup.test_synthetic_act_heldout import data


def update_pair():
    from kedalion.bringup.synthetic_stats_comparison import IMAGES

    rows = [{"index": 0, "target_global_ids": [0, 0], "action_is_pad": [False, True]}]
    source = {0: {"observation.state": [1.0] * 12, "action": [2.0] * 12}}
    native = {k: {"mean": [1.0] * 12, "std": [0.0] * 12} for k in ("observation.state", "action")}
    ctrl = copy.deepcopy(native)
    ctrl["action"]["mean"][0] = 2
    eps = np.float32(1e-8)

    def witness(stats, loss):
        expected = _expected(rows, source, _scale(stats, eps))
        forward = {
            k: {"sha256": dg, "dtype": "torch.float32", "shape": dims}
            for k, (dg, dims) in expected.items()
        }
        for k in IMAGES:
            forward[k] = {"sha256": "a" * 64, "shape": [1, 3, 4, 8], "dtype": "torch.float32"}
        forward["action_is_pad"] = {"sha256": "b" * 64, "dtype": "torch.bool", "shape": [1, 2]}
        return {
            "rows": [{"original_id": 0}],
            "runtime": {"device": "cpu", "num_processes": 1, "num_workers": 0},
            "forward_tensors": forward,
            "loss": loss,
        }

    return rows, source, eps, native, ctrl, witness(native, 1.5), witness(ctrl, 1.25)


def test_actual_source_and_both_normalized_forwards_are_reconciled():
    from kedalion.bringup.synthetic_stats_comparison import paired_update

    r = paired_update(*update_pair())
    assert r["native_loss"] == 1.5 and r["control_loss"] == 1.25 and r["loss_change"] == -0.25
    assert r["image_and_mask_matches"] == 4 and r["verified_motion_tensors"] == 4
    assert r["changed_motion"] == ["action"]


@pytest.mark.parametrize(
    "change",
    ["different_input", "control_uses_native", "wrong_image", "missing_mask", "loss", "runtime"],
)
def test_wrong_intervention_or_nonmatching_source_is_detected(change):
    from kedalion.bringup.synthetic_stats_comparison import IMAGES, paired_update

    rows, src, eps, a, b, ref, ctrl = update_pair()
    if change == "different_input":
        ctrl["rows"][0]["original_id"] = 2
    if change == "control_uses_native":
        ctrl["forward_tensors"]["action"] = ref["forward_tensors"]["action"]
    if change == "wrong_image":
        ctrl["forward_tensors"][IMAGES[0]]["sha256"] = "2" * 64
    if change == "missing_mask":
        ctrl["forward_tensors"].pop("action_is_pad")
    if change == "loss":
        ctrl["loss"] = float("nan")
    if change == "runtime":
        ctrl["runtime"]["num_workers"] = 1
    with pytest.raises(ValueError):
        paired_update(rows, src, eps, a, b, ref, ctrl)


def test_paired_original_units_comparison_excludes_episode_padding_and_separates_jaw():
    from kedalion.bringup.synthetic_stats_comparison import paired_forecasts

    rows, oracle = data()
    ref = {key: oracle for key in ("initial", "trained", "initial_swap", "trained_swap")}
    altered = oracle.copy()
    altered[:, :, 0] += 2
    altered[:, :, 11] -= 1
    ctrl = ref | {"trained": altered}
    report = paired_forecasts(rows, ref, ctrl)
    steps = report["trained"]["pooled"]
    assert [h["n"] for h in steps] == [6, 4, 2, 0]
    assert steps[0]["mean_abs_prediction_change"]["left_shoulder_pan.pos"] == 2.0
    assert steps[0]["mean_signed_prediction_change"]["right_gripper.pos"] == -1
    assert steps[0]["mae_change"]["right_gripper.pos"] == 1
    assert steps[0]["mae_change"]["left_shoulder_pan.pos"] == 2
    assert steps[-1]["mean_abs_prediction_change"] is None
    assert report["trained"]["by_source_episode"]["193"][1]["n"] == 2
    assert report["initial"]["pooled"][0]["mae_change"]["left_shoulder_pan.pos"] == 0


def test_mismatched_condition_or_numeric_horizon_is_refused():
    from kedalion.bringup.synthetic_stats_comparison import paired_forecasts

    rows, p = data()
    ref = {k: p for k in ("initial", "trained", "initial_swap", "trained_swap")}
    with pytest.raises(ValueError):
        paired_forecasts(rows, ref, {"trained": p})
    with pytest.raises(ValueError):
        paired_forecasts(rows, ref, ref | {"trained": p[:, :3]})
