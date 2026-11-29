import mujoco
import numpy as np
import pytest


def make_arm(joint='<joint name="a" axis="0 0 1"/>'):
    return mujoco.MjModel.from_xml_string(
        '<mujoco><worldbody><geom name="floor" type="plane" size="1 1 .01"/>'
        '<geom name="obstacle" type="sphere" pos="1 0 0" size=".01"/>'
        f'<body name="arm">{joint}<geom name="mass" size=".02"/>'
        '<body name="weld" pos=".4 0 0"><body name="elbow" pos=".3 0 0">'
        '<joint name="b" axis="0 1 0"/><geom name="tip" type="sphere" pos=".3 0 0" size=".01"/>'
        "</body></body></body></worldbody></mujoco>"
    )


def test_hinge_reach_includes_welded_offsets_and_both_moving_surfaces():
    from kedalion.sim.s9_interval_bounds import geometry_hinge_radii, pair_family_coefficients

    m = make_arm()
    radii = geometry_hinge_radii(m, [m.geom(n).id for n in ["floor", "tip", "mass", "obstacle"]])
    tip, mass = m.geom("tip").id, m.geom("mass").id
    np.testing.assert_allclose(radii[tip], [1.01, 0.31], rtol=0, atol=2e-14)
    np.testing.assert_array_equal(radii[m.geom("floor").id], [0.0, 0.0])
    assert radii[m.geom("obstacle").id].sum() == 0
    p = pair_family_coefficients(
        radii, [("cross", tip, mass), ("cross", tip, m.geom("floor").id)], ["cross"]
    )
    assert len(p) == 1
    assert np.max(p[0][:, 0]) >= 1.03
    assert np.max(p[0][:, 1]) >= 0.31


@pytest.mark.parametrize("joint", ['<joint type="slide"/>', '<joint pos=".01 0 0"/>'])
def test_unsupported_pivot_or_joint_fails_closed(joint):
    from kedalion.sim.s9_interval_bounds import geometry_hinge_radii

    with pytest.raises(ValueError):
        geometry_hinge_radii(make_arm(joint), [3])


def test_bound_includes_swept_movement_from_both_geom_endpoints_and_strict_equality():
    from kedalion.sim.s9_interval_bounds import interval_lower_bounds, subdivide

    A = (np.array([[0.5, 0.2], [0.3, 0.4]]),)
    low = interval_lower_bounds([0.09], [0.08], [0.2, 0.1], A)
    assert 0.01999999999998 < low[0] <= 0.02
    got = subdivide(
        [0.0],
        [0.0],
        lambda _: np.array([0.04]),
        (np.array([[1.0]]),),
        np.array([0.04]),
        max_depth=1,
    )
    assert {x["status"] for x in got} == {"unresolved"}
    assert [(x["left"], x["right"]) for x in got] == [(0, 1), (1, 2)]


def test_moving_sphere_can_hold_between_two_clear_poses_and_budget_exhausts_honestly():
    from kedalion.sim.s9_interval_bounds import (
        geometry_hinge_radii,
        pair_family_coefficients,
        subdivide,
    )

    m = make_arm()
    data = mujoco.MjData(m)
    ia, ib = m.geom("tip").id, m.geom("obstacle").id
    rad = geometry_hinge_radii(m, [ia, ib])
    coeff = pair_family_coefficients(rad, [("gap", ia, ib)], ["gap"])

    def observe(q):
        data.qpos[:] = q
        mujoco.mj_forward(m, data)
        return np.array([mujoco.mj_geomDistance(m, data, ia, ib, 2.0, None)])

    lo, hi = np.array([-0.55, 0.0]), np.array([0.55, 0.0])
    h = np.array([0.04])
    assert observe(lo) > h and observe(hi) > h and observe((lo + hi) / 2) < 0
    assert {x["status"] for x in subdivide(lo, hi, observe, coeff, h, max_depth=0)} == {
        "unresolved"
    }
    assert any(
        x["status"] == "sampled_hold" for x in subdivide(lo, hi, observe, coeff, h, max_depth=2)
    )
    static = subdivide(lo, lo, observe, coeff, h, max_depth=0)
    assert len(static) == 1 and static[0]["status"] == "covered"


def test_box_and_cylinder_have_finite_radii_around_their_hinge():
    from kedalion.sim.s9_interval_bounds import geometry_hinge_radii

    model = mujoco.MjModel.from_xml_string(
        '<mujoco><worldbody><body><joint/><geom name="a" type="box" size=".1 .2 .3"/>'
        '<geom name="b" type="cylinder" size=".1 .2"/></body></worldbody></mujoco>'
    )
    rs = geometry_hinge_radii(model, [model.geom("a").id, model.geom("b").id])
    assert rs[0, 0] >= np.sqrt(0.1**2 + 0.2**2 + 0.3**2)
    assert rs[1, 0] >= np.hypot(0.1, 0.2)
