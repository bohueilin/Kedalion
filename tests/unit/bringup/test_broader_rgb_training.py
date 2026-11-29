"""Native broad/compact treatments share a frozen scale and a timing-only optimizer budget."""

import copy

import numpy as np
import pytest


def test_budget_uses_only_post_warmup_times_both_datasets_and_all_seeds():
    from kedalion.bringup.broader_rgb_training import choose_budget

    rule = {
        "timing_steps": 6,
        "warmup_steps": 2,
        "candidates": [100, 50, 25],
        "training_ceiling_wall_s": 500,
        "per_process_ceiling_wall_s": 130,
        "reserve_per_process_s": 15,
        "rate_multiplier": 1.5,
    }
    times = {"compact": [4, 11, 11.5, 12, 12.5, 13], "broad": [1, 13, 14, 15, 16, 17]}
    r = choose_budget(times, rule, [1904, 1905, 1906])
    assert r["eligible_updates"] == 50 and r["per_update_wall_s"] == {"compact": 0.5, "broad": 1.0}
    assert r["projections"][0]["fits"] is False and r["projections"][1]["fits"] is True
    assert r["projections"][1]["all_six_wall_s"] == pytest.approx(427.5)


@pytest.mark.parametrize(
    "error", ["backwards", "incomplete", "missing", "all_over", "boolean", "duplicate_seed"]
)
def test_budget_cannot_freeze_incomplete_or_oversized_trials(error):
    from kedalion.bringup.broader_rgb_training import choose_budget

    r = {
        "timing_steps": 4,
        "warmup_steps": 1,
        "candidates": [20],
        "training_ceiling_wall_s": 999,
        "per_process_ceiling_wall_s": 999,
        "reserve_per_process_s": 1,
        "rate_multiplier": 1,
    }
    times = {"compact": [1, 2, 3, 4], "broad": [1, 2, 3, 4]}
    seeds = [1, 2, 3]
    if error == "backwards":
        times["broad"] = [2, 1, 3, 4]
    if error == "incomplete":
        times["compact"].pop()
    if error == "missing":
        del times["broad"]
    if error == "all_over":
        r["per_process_ceiling_wall_s"] = 2
    if error == "boolean":
        times["compact"][-1] = True
    if error == "duplicate_seed":
        seeds = [1, 1, 3]
    with pytest.raises(ValueError):
        choose_budget(times, r, seeds)


def stats(n):
    return {
        k: {
            "mean": [float(n)] * 12,
            "std": [0.5] * 12,
            "count": [n],
            "min": [0.0] * 12,
            "max": [2.0 * n] * 12,
        }
        for k in ("action", "observation.state")
    } | {"extra": {"count": [n]}}


def test_effective_motion_scale_is_identical_while_native_population_counts_survive():
    from kedalion.bringup.broader_rgb_training import common_motion_scale

    native = stats(5952)
    common = stats(124)
    original = copy.deepcopy(native)
    fixed, rep = common_motion_scale(native, common)
    assert native == original
    for k in ("observation.state", "action"):
        assert fixed[k]["mean"] == common[k]["mean"] and fixed[k]["std"] == common[k]["std"]
        assert fixed[k]["count"] == [5952] and fixed[k]["max"] == native[k]["max"]
    assert fixed["extra"] == native["extra"]
    _, compact = common_motion_scale(common, common)
    assert compact["effective_motion_sha256"] == rep["effective_motion_sha256"]
    assert set(rep["replaced_numeric_fields"]) == {"action.mean", "observation.state.mean"}


@pytest.mark.parametrize("bad", ["zero", "nonfinite", "short", "bool", "missing"])
def test_invalid_common_or_native_scale_is_refused(bad):
    from kedalion.bringup.broader_rgb_training import common_motion_scale

    n, c = stats(124), stats(5952)
    if bad == "zero":
        c["action"]["std"][0] = -1
    if bad == "nonfinite":
        n["observation.state"]["mean"][0] = np.inf
    if bad == "short":
        c["action"]["mean"].pop()
    if bad == "bool":
        c["action"]["mean"][0] = True
    if bad == "missing":
        del c["observation.state"]["std"]
    with pytest.raises(ValueError):
        common_motion_scale(n, c)
