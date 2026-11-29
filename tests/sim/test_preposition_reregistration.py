import math

import numpy as np
import pytest


def test_wrong_model_applies_the_inverse_of_a_rotation_then_a_world_shift():
    from kedalion.sim.preposition_reregistration import inverse_mount, registration_cases

    cases = registration_cases(0.015, math.radians(2))
    assert len(cases) == 5 and cases[0] == ("nominal", (0.0, 0.0), 0.0)
    for _, shift, yaw in cases[1:]:
        assert math.hypot(*shift) == pytest.approx(0.015)
        assert abs(math.degrees(math.atan2(shift[1], shift[0])) % 45 - 22.5) < 1e-12
        back, reverse_yaw = inverse_mount(shift, yaw)
        assert reverse_yaw == -yaw
        c, s = math.cos(yaw), math.sin(yaw)
        matrix = np.array([[c, -s], [s, c]])
        p = np.array([0.13, -0.17])
        np.testing.assert_allclose(matrix.T @ (matrix @ p + shift) + back, p)
        assert not np.allclose(back, -np.asarray(shift))


def test_unserved_opportunities_and_failed_routes_have_separate_outcomes():
    from kedalion.sim.preposition_reregistration import delivery
    from kedalion.sim.whole_arm_gauge import POSE_TOL_M

    assert delivery(None, None) == "unserved"
    assert delivery(False, 0.0) == "target_only"
    assert delivery(True, 2 * POSE_TOL_M) == "route_only"
    assert delivery(False, 2 * POSE_TOL_M) == "neither"
    assert delivery(True, POSE_TOL_M) == "target_and_route"
    for args in [(None, 1.0), (True, None), (False, -1.0), (False, float("nan"))]:
        with pytest.raises(ValueError):
            delivery(*args)
