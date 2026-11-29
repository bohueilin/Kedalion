"""Identical group numbers alone cannot establish a paired simulated trajectory comparison."""

import numpy as np
import pytest

from kedalion.sim.trajectory_comparison import compare_trajectories


def example(error):
    group = np.array([7, 7, 9, 9])
    q = np.zeros((4, 3, 12))
    q[:, :, 0] = np.array([0.0, 1.0, 2.0])
    applied = np.ones((4, 3, 3))
    q[:, :, 3:6] = np.arange(3)[None, :, None]
    delta = np.zeros((4, 3, 3))
    delta[:, :, 0] = error / 1000
    return {
        "group": group,
        "direction": np.array([-1, 1, -1, 1]),
        "paired": q,
        "applied": applied,
        "right_after": q[:, :, 3:6] + applied,
        "next_error_m": delta,
    }


def stock(error):
    t = example(error)
    q = t.pop("paired")
    t.pop("applied")
    t.pop("right_after")
    q[:] = 0
    z = np.zeros((4, 3))
    return t | {
        "q_before": q,
        "q_after": q.copy(),
        "goal_rad": q.copy(),
        "left_initial_m": z,
        "right_initial_m": z.copy(),
        "left_site_m": t["next_error_m"].copy(),
        "right_site_m": np.zeros((4, 3, 3)),
        "time_after_s": np.broadcast_to(np.arange(3) / 30, (4, 3)),
    }


@pytest.mark.parametrize(("builder", "response"), [(example, 1.0), (stock, None)])
def test_original_path_join_rebuilds_trajectory_scores(builder, response):
    result = compare_trajectories(builder(2.0), builder(5.0), response=response)
    assert result["groups"] == 2 and result["episodes"] == 4 and result["steps"] == 12
    assert result["reference_mean_mm"] == 2.0 and result["control_mean_mm"] == 5.0
    assert result["control_minus_reference_mm"] == {7: 3.0, 9: 3.0}


@pytest.mark.parametrize(
    "fault", ["sign", "source", "forcing", "response", "continuity", "nan", "future_count"]
)
def test_plausible_but_unpaired_kinematic_sources_refuse(fault):
    a, b = example(2.0), example(5.0)
    r = 1.0
    if fault == "sign":
        b["direction"] = b["direction"][::-1]
    if fault == "source":
        b["group"] += 1
    if fault == "forcing":
        b["paired"][0, 1, 0] += 1
    if fault == "response":
        r = 0.5
    if fault == "continuity":
        b["right_after"][0, 0, 1] += 1
    if fault == "nan":
        b["next_error_m"][2, 2, 1] = np.nan
    if fault == "future_count":
        b["next_error_m"] = b["next_error_m"][:, :-1]
    with pytest.raises(ValueError):
        compare_trajectories(a, b, response=r)


@pytest.mark.parametrize(
    "fault", ["plant", "native_goals", "native_sites", "native_clock", "native_state"]
)
def test_native_pairs_bind_commands_state_clock_and_measured_sites(fault):
    a, b = stock(3.0), stock(5.0)
    if fault == "plant":
        b = example(5.0)
    if fault == "native_goals":
        b["goal_rad"][0, 1, 1] += 1
    if fault == "native_sites":
        b["right_site_m"][1, 0, 0] += 0.01
    if fault == "native_clock":
        b["time_after_s"] = b["time_after_s"].copy() + 0.001
    if fault == "native_state":
        b["q_after"][0, 0, 1] = 2.0
    with pytest.raises(ValueError):
        compare_trajectories(a, b, response=None)
