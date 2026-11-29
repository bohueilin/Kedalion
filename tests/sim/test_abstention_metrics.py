"""Verify conditional action error, actual movement and paired original-start reporting."""

import json

import numpy as np
import pytest

from kedalion.stats import wilson_interval


def trace(sign):
    n, ticks = 4, 3
    command = np.zeros((n, ticks, 3))
    command[:2, 1:, 0] = sign * 3
    executed = command.copy()
    executed[0, 2, 0] = 0
    clipped = np.zeros_like(executed, dtype=bool)
    clipped[0, 2, 0] = True
    raw = np.full_like(command, np.nan)
    raw[:3, 1:, 0] = 99
    raw[:3, 1:, 1:] = 0
    offset = np.zeros_like(command)
    offset[:2, 1:, 0] = 0.005
    errors = np.zeros_like(command)
    errors[2:, :, 2] = 0.008
    return {
        "group": np.array([10, 10, 11, 11]),
        "direction": np.array([-1, 1, -1, 1]),
        "history_rad": np.zeros((n, ticks, 2, 6)),
        "raw_deg": raw,
        "issued_deg": command,
        "executed_deg": executed,
        "target_deg": np.tile([3 * sign, 0, 0], (n, 1)),
        "clipped": clipped,
        "receiver_offset_m": offset,
        "next_error_m": errors,
        "decision": np.array(["follow" if sign == 1 else "mirror"] * 2 + ["malformed", "missing"]),
        "component": np.array([sign, sign, 0, 0]),
        "present": np.array([True, True, True, False]),
    }


def test_movement_clipping_coverage_and_error_use_their_own_denominators():
    from kedalion.sim.abstention_metrics import summarize_cell

    s = summarize_cell(trace(1), trace(-1))
    assert s["groups"] == [10, 11]
    assert s["first_by_group_deg"] == [0.0, 1.0]
    assert s["trajectory_by_group_mm"] == [0.0, 8.0]
    assert s["first_mae_deg"] == 0.5
    assert s["conditional_first_mae_deg"] == 0
    assert s["trajectory_mm"] == 4.0
    assert s["max_receiver_displacement_mm"] == 5.0
    assert (s["presentations"], s["accepted_presentations"], s["declined_presentations"]) == (
        8,
        4,
        4,
    )
    assert (s["all_accepted_groups"], s["all_declined_groups"]) == (1, 1)
    assert s["all_accepted_wilson95"] == list(wilson_interval(1, 2))
    assert s["all_declined_wilson95"] == list(wilson_interval(1, 2))
    assert s["decision_counts"]["missing"] == s["decision_counts"]["malformed"] == 2
    assert s["decision_counts"]["blank"] == 0
    assert (s["raw_proposals"], s["raw_nonzero_commands"], s["raw_peak_deg"]) == (12, 12, 99.0)
    assert (s["issued_nonzero_commands"], s["executed_nonzero_commands"]) == (8, 6)
    assert (s["clipped_ticks"], s["stationary_trajectories"], s["output_commands"]) == (2, 4, 16)
    json.dumps(s, allow_nan=False)


def test_missing_images_have_no_conditional_errors_or_observed_models_outputs():
    from kedalion.sim.abstention_metrics import summarize_cell

    parts = [trace(sign) for sign in (1, -1)]
    for tr in parts:
        tr["decision"] = np.full(4, "missing")
        tr["present"][:] = False
        tr["raw_deg"][:] = np.nan
        tr["issued_deg"][:] = tr["executed_deg"][:] = tr["receiver_offset_m"][:] = 0
        tr["clipped"][:] = False
    s = summarize_cell(*parts)
    assert s["conditional_first_mae_deg"] is None
    assert s["raw_peak_deg"] is None
    assert s["raw_proposals"] == 0
    assert s["all_declined_groups"] == 2
    assert s["accepted_presentations"] == 0
    assert s["first_mae_deg"] == 1.0
    assert s["stationary_trajectories"] == 8


@pytest.mark.parametrize("failure", ["unpaired", "missing_donor", "nonfinite", "partial_raw"])
def test_corrupt_or_incomplete_traces_do_not_enter_a_cell_mean(failure):
    from kedalion.sim.abstention_metrics import summarize_cell

    a, b = trace(1), trace(-1)
    if failure == "unpaired":
        b["group"] = np.array([11, 11, 10, 10])
    if failure == "missing_donor":
        b["direction"][:] = 1
    if failure == "nonfinite":
        a["next_error_m"][0, 0, 0] = np.nan
    if failure == "partial_raw":
        a["raw_deg"][0, 1, 0] = np.nan
    with pytest.raises(ValueError):
        summarize_cell(a, b)


def test_pair_whole_starts_then_bootstrap_the_differences():
    from kedalion.sim.abstention_metrics import compare_cells

    a = {"groups": [10, 11], "first_by_group_deg": [0, 2], "trajectory_by_group_mm": [3, 2]}
    b = {"groups": [10, 11], "first_by_group_deg": [1, 1], "trajectory_by_group_mm": [3, 2]}
    contrasts = compare_cells(a, b)
    action = contrasts["first_mae_deg"]
    assert (action["mean"], action["per_group"], action["interval"]) == (0, [-1, 1], [-1, 1])
    assert (action["lower_groups"], action["tied_groups"]) == (1, 0)
    motion = contrasts["trajectory_mm"]
    assert (motion["mean"], motion["interval"], motion["tied_groups"]) == (0, [0, 0], 2)
    with pytest.raises(ValueError):
        compare_cells(a, dict(b, groups=[11, 10]))


def test_integer_presence_and_clipping_values_are_refused_before_boolean_indexing():
    from kedalion.sim.abstention_metrics import summarize_cell

    for key in ("present", "clipped"):
        a, b = trace(1), trace(-1)
        a[key] = a[key].astype(int)
        with pytest.raises(ValueError, match="boolean"):
            summarize_cell(a, b)
