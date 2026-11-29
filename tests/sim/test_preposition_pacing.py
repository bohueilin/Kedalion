import numpy as np
import pytest


@pytest.mark.parametrize("profile", ["uniform", "arrival", "initial", "both"])
def test_equal_time_tapes_share_geometric_route_turnaround_and_max_speed(profile):
    from kedalion.sim.preposition_pacing import profiled_tape

    t = np.arange(65, dtype=float)
    path = np.column_stack((np.minimum(32, t), np.maximum(0, t - 32)))
    raw, phase, progress = profiled_tape(path, profile, dwell_ticks=30)
    assert phase.tolist() == [0] * 160 + [1] * 30 + [2] * 160
    assert progress[0] == 0 and progress[-1] == 64 and np.any(progress == 32)
    assert np.all(np.diff(progress) > 0) and np.max(np.diff(progress)) <= 0.5
    assert raw.shape == (350, 2)
    np.testing.assert_array_equal(raw[:160, 0], np.minimum(32, progress[1:]))
    np.testing.assert_array_equal(raw[:160, 1], np.maximum(0, progress[1:] - 32))
    np.testing.assert_array_equal(raw[160:190], np.tile(path[-1], (30, 1)))
    np.testing.assert_array_equal(raw[190:], np.vstack([raw[:159][::-1], path[0]]))
    if profile == "arrival":
        assert 0.5 == progress[1] and progress[-1] - progress[-2] < 0.01
    if profile == "initial":
        assert progress[1] < 0.01 and progress[-1] - progress[-2] == 0.5
    if profile == "both":
        assert progress[1] < 0.01 and progress[-1] - progress[-2] < 0.01


def test_settling_requires_a_stable_static_reference_and_persistent_observation():
    from kedalion.sim.preposition_pacing import settling

    ref = np.zeros((6, 2))
    ref[0, 0] = 2.0
    motion = np.zeros((8, 2))
    motion[:2, 0] = [1.0, 0.7]
    motion[2, 0] = 0.1
    motion[3, 0] = 0.8
    motion[:, 1] = 50.0
    v = settling(motion, ref, [0], 0.5, 3, reference_complete=True, dwell_complete=True)
    assert v["status"] == "observed" and v["onset_substep"] == 4
    late = motion.copy()
    late[4, 0] = 1
    v = settling(late, ref, [0], 0.5, 3, reference_complete=True, dwell_complete=True)
    assert v["status"] == "right_censored" and v["onset_substep"] is None
    ref[-2, 0] = 2.0
    assert (
        settling(motion, ref, [0], 0.5, 3, reference_complete=True, dwell_complete=True)[
            "reference_status"
        ]
        == "unstable"
    )


def test_missing_trajectory_and_refused_static_are_reported_independently():
    from kedalion.sim.preposition_pacing import settling

    ref = np.zeros((1, 2))
    v = settling(None, ref, [0], 0.5, 3, reference_complete=False, dwell_complete=False)
    assert v["status"] == "terminal_not_sent" and v["reference_status"] == "refused"
    v = settling(np.zeros((2, 2)), ref, [0], 0.5, 3, reference_complete=False, dwell_complete=False)
    assert v["status"] == "trajectory_incomplete" and v["reference_status"] == "refused"
    v = settling(np.zeros((8, 2)), ref, [0], 0.5, 3, reference_complete=False, dwell_complete=True)
    assert v["status"] == "no_stable_reference" and v["onset_substep"] is None
