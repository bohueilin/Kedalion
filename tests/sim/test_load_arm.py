"""load_arm: zero compiler warnings, 1/300 s, LeRobot joint names (appendix Table 9). Sim-only."""

import mujoco
import pytest

from kedalion.sim.model import MOTORS, TIMESTEP_S, ModelCompileWarning, load_arm

# MuJoCo 3.17.0 compiles this with exactly one warning ("flex 'f' is not rigid ...").
FLEX_XML = (
    '<mujoco><worldbody><flexcomp name="f" type="grid" count="3 3 1" spacing=".05 .05 .05" '
    'radius=".01" dim="2"/></worldbody></mujoco>'
)


def test_vendored_arm_compiles_with_zero_warnings_at_1_300_s(so101_xml):
    model = load_arm(so101_xml)
    assert model.opt.timestep == pytest.approx(TIMESTEP_S)
    assert model.opt.integrator == mujoco.mjtIntegrator.mjINT_IMPLICITFAST


def test_any_compiler_warning_raises_instead_of_printing(tmp_path):
    xml = tmp_path / "flex.xml"
    xml.write_text(FLEX_XML, encoding="utf-8")
    with pytest.raises(ModelCompileWarning, match="not rigid"):
        load_arm(xml)


def test_joint_names_are_the_lerobot_motor_names_in_qpos_order(so101_xml):
    model = load_arm(so101_xml)
    assert [model.joint(i).name for i in range(model.njnt)] == list(MOTORS)
    assert [int(model.jnt_qposadr[i]) for i in range(model.njnt)] == list(range(len(MOTORS)))


def test_model_zero_pose_has_no_contacts(so101_xml):
    model = load_arm(so101_xml)
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    assert mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "table") >= 0
    assert data.ncon == 0
