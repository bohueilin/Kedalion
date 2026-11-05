"""Two-arm composition (appendix Table 9 Deliverable 2 geometry). Sim-only."""

import math

import mujoco
import numpy as np
import pytest

from kedalion.sim.model import MOTORS, TIMESTEP_S, bimanual_model

OFFSET = (0.0, -0.4, 0.0)  # test input only; the rig's base-to-base transform is TBD-measure


@pytest.fixture(scope="module")
def two_arms(so101_xml):
    return bimanual_model(so101_xml, OFFSET)


def test_composition_keeps_1_300_s_and_the_models_own_solver_options(two_arms):
    opt = two_arms.opt
    assert opt.timestep == pytest.approx(TIMESTEP_S)
    assert opt.integrator == mujoco.mjtIntegrator.mjINT_IMPLICITFAST
    assert opt.cone == mujoco.mjtCone.mjCONE_ELLIPTIC
    # so101.xml <option> as quoted in Table 9 "Model of record"
    assert (opt.impratio, opt.iterations, opt.ls_iterations) == (10.0, 10, 20)


def test_joint_names_are_prefixed_left_then_right(two_arms):
    names = [two_arms.joint(i).name for i in range(two_arms.njnt)]
    assert names == [f"left_{m}" for m in MOTORS] + [f"right_{m}" for m in MOTORS]


def test_bases_sit_where_placed_and_the_zero_pose_has_no_contacts(two_arms):
    data = mujoco.MjData(two_arms)
    mujoco.mj_forward(two_arms, data)
    np.testing.assert_allclose(data.body("left_base").xpos, (0.0, 0.0, 0.0))
    np.testing.assert_allclose(data.body("right_base").xpos, OFFSET)
    assert data.ncon == 0
    assert mujoco.mj_getTotalmass(two_arms) == pytest.approx(2 * 0.64545, abs=1e-6)


def test_right_yaw_turns_the_right_base_about_z(so101_xml):
    model = bimanual_model(so101_xml, (0.0, -0.8, 0.0), right_yaw_rad=math.pi / 2)
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    x_axis = data.body("right_base").xmat.reshape(3, 3) @ np.array([1.0, 0.0, 0.0])
    np.testing.assert_allclose(x_axis, (0.0, 1.0, 0.0), atol=1e-12)


def test_offset_needs_three_values(so101_xml):
    with pytest.raises(ValueError, match="3 values"):
        bimanual_model(so101_xml, (0.0, -0.4))


def test_one_simulated_second_raises_no_runtime_warning(two_arms):
    data = mujoco.MjData(two_arms)
    for _ in range(round(1.0 / TIMESTEP_S)):
        mujoco.mj_step(two_arms, data)
    counts = {
        name: data.warning[int(value)].number
        for name, value in mujoco.mjtWarning.__members__.items()
        if name != "mjNWARNING"
    }
    assert set(counts.values()) == {0}, counts
