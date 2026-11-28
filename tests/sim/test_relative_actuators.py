"""Native held-target integration under the synthetic two-arm model."""

import mujoco
import numpy as np
import pytest

from kedalion.sim.model import bimanual_model


@pytest.fixture(scope="module")
def xml(so101_xml):
    return so101_xml


def test_single_slot_is_ten_native_steps_and_outcome_uses_achieved_pose(xml):
    from kedalion.sim.relative_actuators import ActuatorStudy

    runner = ActuatorStudy.from_xml(xml, "stock")
    tr = runner.rollout([96], "hold", ticks=1)
    model = bimanual_model(xml, [0, -0.4, 0])
    assert tr["goal_rad"].shape == (2, 1, 12)
    for ep in range(2):
        d = mujoco.MjData(model)
        d.qpos[:] = tr["q_before"][ep, 0]
        mujoco.mj_forward(model, d)
        initial = d.site("left_gripperframe").xpos - d.site("right_gripperframe").xpos
        d.ctrl[:] = tr["goal_rad"][ep, 0]
        mujoco.mj_step(model, d, nstep=10)
        mujoco.mj_forward(model, d)
        np.testing.assert_array_equal(d.qpos, tr["q_after"][ep, 0])
        np.testing.assert_allclose(
            d.site("left_gripperframe").xpos - d.site("right_gripperframe").xpos - initial,
            tr["next_error_m"][ep, 0],
            atol=2e-15,
            rtol=0,
        )
        assert tr["time_after_s"][ep, 0] == pytest.approx(1 / 30)
        assert tr["contacts_after"][ep, 0].sum() == d.ncon
        assert not np.allclose(tr["goal_rad"][ep, 0], tr["q_after"][ep, 0])


def test_policy_consumes_current_achieved_state_and_declared_frames(xml):
    from kedalion.sim.relative_actuators import ActuatorStudy

    runner = ActuatorStudy.from_xml(xml, "gravity_only")
    seen = []

    def policy(obs):
        seen.append({key: x.copy() for key, x in obs.items()})
        return np.tile([0.03, -0.01, 0.02], (len(obs["paired"]), 1))

    trace = runner.rollout([96, 97], policy, ticks=4)
    np.testing.assert_array_equal(trace["q_before"][:, 1:], trace["q_after"][:, :-1])
    np.testing.assert_array_equal(
        np.stack([o["paired"][:, :3] for o in seen], axis=1), trace["q_before"][:, :, :3]
    )
    np.testing.assert_array_equal(
        np.stack([o["paired"][:, 3:6] for o in seen], axis=1), trace["q_before"][:, :, 6:9]
    )
    np.testing.assert_allclose(
        trace["next_error_m"][:, :-1], np.stack([o["structured"][:, 3:6] for o in seen[1:]], axis=1)
    )
    assert not trace["contacts_after"].any()
    assert np.max(abs(trace["q_after"][:, :, :3] - trace["goal_rad"][:, :, :3])) > 0
    assert np.max(abs(trace["q_after"][:, :, 9:] - trace["goal_rad"][:, :, 9:])) > 0


def test_native_controls_are_paired_and_refuse_a_misbound_actuator(xml):
    from kedalion.sim.relative_actuators import ActuatorStudy

    run = ActuatorStudy.from_xml(xml, "no_gravity_contact")
    first = run.rollout([96, 97], "fixed_initial", ticks=3)
    again = run.rollout([97], "fixed_initial", ticks=3)
    for key in ["q_after", "next_error_m", "contacts_after", "goal_rad"]:
        np.testing.assert_array_equal(first[key][2:], again[key])
    np.testing.assert_array_equal(
        first["goal_rad"][:, :, 6:9], np.broadcast_to(first["q_before"][:, :1, 6:9], (4, 3, 3))
    )
    wrong = bimanual_model(xml, [0, -0.4, 0])
    wrong.actuator_trnid[0, 0] = wrong.joint("right_shoulder_pan").id
    with pytest.raises(ValueError, match="transmission"):
        ActuatorStudy(wrong, "stock")


def test_contact_boundary_counters_and_refusal_of_nonfinite_policy(xml):
    from kedalion.sim.relative_actuators import ActuatorStudy, actuator_score

    run = ActuatorStudy.from_xml(xml, "stock")
    trace = run.rollout([97], "teacher", ticks=3)
    m = actuator_score(trace)
    assert m["episodes"] == 2 and m["steps"] == 6
    assert m["sampled_boundary_states"] == 8
    assert m["model_contact_points_at_sampled_boundaries"] == int(
        trace["contacts_after"].sum() + trace["contacts_initial"].sum()
    )
    np.testing.assert_allclose(
        m["receiving_goal_mae_rad"],
        np.mean(abs(trace["goal_rad"][:, :, 6:9] - trace["q_after"][:, :, 6:9]), axis=(0, 1)),
    )
    with pytest.raises(ValueError, match="finite"):
        run.rollout([97], lambda obs: np.full((len(obs["paired"]), 3), np.nan), ticks=1)
