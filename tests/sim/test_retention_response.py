import numpy as np
import pytest

from kedalion.sim import retention_response as model


def test_keeper_and_coindexed_obstacle_are_sensor_identical_across_all_interventions():
    for turn in (-90, 0, 90):
        a = model.trial("keeper", 1, 0.125, 0, turn, 2)
        b = model.trial("coindexed_obstacle", 1, 0.125, 0, turn, 2)
        assert a["contact_mechanism"] != b["contact_mechanism"]
        assert set(a["observed"]) == {"time_ticks", "angle_rad", "load", "ruler_px", "reaction"}
        for name, x in a["observed"].items():
            assert np.array_equal(x, b["observed"][name])
        assert a["native"]["qpos"].shape == (800,)


def test_axial_obstruction_and_open_guide_have_different_mechanical_response():
    open_case = model.trial("open", 1, 0.125, 0, 0, 2)
    caught = model.trial("keeper", 1, 0.125, 0, 0, 2)
    reversed_case = model.trial("keeper", 1, 0.125, 0, -90, 2)
    fixed = model.trial("fixed_obstacle", 1, 0.125, 0, -90, 2)
    assert caught["native"]["upper_force"][-1] < 0
    assert open_case["observed"]["ruler_px"][-1] > caught["observed"]["ruler_px"][-1]
    assert open_case["observed"]["ruler_px"][-1] == reversed_case["observed"]["ruler_px"][-1]
    assert fixed["observed"]["ruler_px"][-1] == caught["observed"]["ruler_px"][-1]
    assert not open_case["native"]["upper_force"].any()


def test_stiction_can_hold_at_one_load_and_allow_motion_at_another():
    m = model.trial("stiction", 1, 0.125, 0, 0, 2)
    s = model.trial("stiction", 1, 0.125, 0, 0, 4)
    assert s["observed"]["ruler_px"][-1] > m["observed"]["ruler_px"][-1]
    assert not m["native"]["upper_force"].any()
    assert s["native"]["qvel"][-1] > 0
    with pytest.raises(ValueError):
        model.trial("unmeasured bench", 1, 0.125, 0, 0, 4)
