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
        "time_after_s": np.broadcast_to(np.arange(1, 4) / 30, (4, 3)),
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


@pytest.mark.parametrize("fault", ["late_error", "forcing_end", "missing_forcing", "both_clocks"])
def test_refuses_plausible_partial_measurements(fault):
    native = fault == "both_clocks"
    a, b = (stock(2), stock(5)) if native else (example(2), example(5))
    if fault == "late_error":
        for x in (a, b):
            x["current_error_m"] = x["next_error_m"].copy()
        b["next_error_m"][0, 0, 0] = 0
    if fault in ("forcing_end", "missing_forcing"):
        a["donor_profile"] = np.array([0.0, 0.25, 0.5, 1.0])
        if fault == "forcing_end":
            b["donor_profile"] = a["donor_profile"].copy()
            b["donor_profile"][-1] = 0
    if native:
        for x in (a, b):
            x["time_after_s"] = np.ones((4, 3))
    with pytest.raises(ValueError):
        compare_trajectories(a, b, response=None if native else 1.0)


@pytest.mark.parametrize(
    "fault", ["none", "wrong_final_error", "wrong_terminal_donor", "shifted_inputs"]
)
def test_single_arm_rebuild_includes_the_last_kinematic_tick(so101_xml, fault):
    import mujoco

    from kedalion.sim.relative_motion import RelativeMotionPlant

    engine = RelativeMotionPlant.from_xml(so101_xml)
    profile = np.array([0.0, 0.25, 0.8, 0.7])
    tr = engine.rollout([24], "hold", ticks=3, donor_profile=profile)
    other = {k: v.copy() for k, v in tr.items()}
    if fault == "wrong_final_error":
        other["next_error_m"][:, -1] = 0
    if fault == "wrong_terminal_donor":
        profile[-1] = -0.8
    if fault == "shifted_inputs":
        other["paired"][:, 1:, 6] += 0.4
    args = dict(
        response=1.0, model=mujoco.MjModel.from_xml_path(str(so101_xml)), donor_profile=profile
    )
    if fault == "none":
        result = compare_trajectories(tr, other, **args)
        assert result["mean_difference_mm"] == 0
        assert result["reference_mean_mm"] == pytest.approx(
            1000 * np.linalg.norm(tr["next_error_m"], axis=2).mean()
        )
    else:
        with pytest.raises(ValueError):
            compare_trajectories(tr, other, **args)


def test_same_substituted_distal_native_goals_disagree_with_the_original_command(so101_xml):
    import math

    import mujoco

    from kedalion.sim.relative_actuators import ActuatorStudy

    # A tiny generated source exercises the original stock goal layout.
    source = ActuatorStudy.from_xml(so101_xml, "stock").rollout([3], "fixed_initial", ticks=2)
    model = mujoco.MjModel.from_xml_path(str(so101_xml))
    profile = [math.sin(math.tau * i / 32) for i in range(3)]
    args = dict(response=None, model=model, donor_profile=profile)
    assert compare_trajectories(source, source, **args)["mean_difference_mm"] == 0
    source["goal_rad"][:, -1, 3] += 0.01
    with pytest.raises(ValueError, match="donor commands"):
        compare_trajectories(source, source, **args)
