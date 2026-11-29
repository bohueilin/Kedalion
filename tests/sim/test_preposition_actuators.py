import mujoco
import numpy as np
import pytest


def model():
    return mujoco.MjModel.from_xml_string(
        '<mujoco><option gravity="0 0 0" timestep="0.01"/><worldbody><body>'
        '<joint name="j" type="slide" axis="1 0 0"/><geom size=".03" mass="1"/>'
        '</body></worldbody><actuator><position joint="j" kp="10" ctrlrange="-.2 .2" '
        'forcerange="-2 2"/></actuator></mujoco>'
    )


def measured(response="OK", hits=0):
    from kedalion.sim.preposition_actuators import GeometrySample

    return GeometrySample(response, (0.08,) * 4, (hits, 0, 0), (), ())


def test_outbound_dwell_and_exact_reverse_have_separate_command_boundaries():
    from kedalion.sim.preposition_actuators import command_tape

    Q = np.array([[0.0, 0.2], [1.0, 0.3], [2.0, 0.3]])
    q, phase = command_tape(Q, 2, 2)
    np.testing.assert_allclose(q[:, 0], [0.5, 1, 1.5, 2, 2, 2, 1.5, 1, 0.5, 0])
    assert phase.tolist() == [0] * 4 + [1] * 2 + [2] * 4
    np.testing.assert_array_equal(q[-1], Q[0])
    with pytest.raises(ValueError):
        command_tape(Q, 0, 2)


def test_observed_penetration_between_two_clear_goals_absorbs_every_later_write():
    from kedalion.sim.preposition_actuators import follow

    def monitor(q, *, nominal):
        return measured(hits=int(0.01 < q[0] < 0.04))

    tr, stop = follow(model(), np.zeros(1), np.array([[0.05], [0.1]]), "kinematic", 2, monitor)
    assert stop["reason"] == "post_substep" and stop["command"] == 0 and stop["substep"] == 1
    assert stop["issued_commands"] == 1 and len(tr["qpos"]) == 2
    assert tr["native_count"][-1].tolist() == [1, 0, 0]
    assert stop["response"] == "OK"
    np.testing.assert_allclose(tr["qpos"][-1], [0.025])


def test_refused_proposal_issues_no_command_and_keeps_initial_state():
    from kedalion.sim.preposition_actuators import follow

    def monitor(q, *, nominal):
        return measured("HOLD" if q[0] > 0.04 else "OK")

    tr, stop = follow(model(), np.zeros(1), np.array([[0.05], [0.1]]), "actuated", 2, monitor)
    assert stop["reason"] == "proposed_goal" and stop["issued_commands"] == 0
    assert stop["command"] == 0 and stop["substep"] == 0 and len(tr["qpos"]) == 1


def test_initial_contact_also_refuses_before_any_command():
    from kedalion.sim.preposition_actuators import follow

    tr, stop = follow(
        model(), np.zeros(1), np.array([[0.05]]), "actuated", 2, lambda q, **kw: measured(hits=1)
    )
    assert stop["reason"] == "initial_actual" and stop["issued_commands"] == 0
    assert len(tr["qpos"]) == 1


def test_native_plant_lags_a_clipped_goal_that_the_matched_kinematic_plant_reaches():
    from kedalion.sim.preposition_actuators import follow

    m = model()
    goals = np.array([[0.6]])
    k, ks = follow(m, np.zeros(1), goals, "kinematic", 4, lambda q, **kw: measured("SLOW"))
    a, as_ = follow(m, np.zeros(1), goals, "actuated", 4, lambda q, **kw: measured("SLOW"))
    assert (
        ks["reason"] == as_["reason"] == "completed"
        and ks["issued_commands"] == as_["issued_commands"] == 1
    )
    np.testing.assert_array_equal(k["effective_goals"], a["effective_goals"])
    assert k["effective_goals"][-1, 0] == k["qpos"][-1, 0] == 0.2
    assert 0 < a["qpos"][-1, 0] < 0.2 and 0 < a["actuator_force"][1:, 0].max() <= 2
    assert np.all(k["actuator_force"] == 0)
    np.testing.assert_array_equal(a["substep"], [0, 1, 2, 3, 4])
    np.testing.assert_array_equal(a["command"], [-1, 0, 0, 0, 0])


@pytest.mark.parametrize(
    "actuator",
    [
        '<motor joint="j" ctrlrange="-.2 .2"/>',
        '<position joint="j" kp="10" gear="2" ctrlrange="-.2 .2"/>',
    ],
)
def test_non_position_or_scaled_transmissions_cannot_be_interpreted_as_joint_goals(actuator):
    from kedalion.sim.preposition_actuators import follow

    m = mujoco.MjModel.from_xml_string(
        '<mujoco><worldbody><body><joint name="j"/><geom size=".03"/></body></worldbody>'
        "<actuator>" + actuator + "</actuator></mujoco>"
    )
    with pytest.raises(ValueError, match="position"):
        follow(m, np.zeros(1), np.zeros((1, 1)), "actuated", 2, lambda q, **kw: measured())


def test_first_native_state_uses_the_actual_geometry_observer_before_the_first_goal():
    from kedalion.sim.preposition_actuators import follow

    def monitor(q, *, nominal):
        return measured(hits=int(not nominal))

    _, stop = follow(model(), np.zeros(1), np.array([[0.05]]), "actuated", 2, monitor)
    assert stop["reason"] == "initial_actual" and stop["issued_commands"] == 0
