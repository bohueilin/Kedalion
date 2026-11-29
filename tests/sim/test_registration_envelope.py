import math

import numpy as np
import pytest


def test_radius_uses_wrapped_yaw_and_the_shift_at_the_pivot():
    from kedalion.sim.registration_envelope import displacement

    assert displacement([0.003, -0.004], 2 * math.pi, 0.5) == pytest.approx(0.005)
    assert displacement([0.0, 0.0], math.pi, 0.5) == pytest.approx(1)
    with pytest.raises(ValueError):
        displacement([float("nan"), 0], 0, 0.5)


def test_each_seed_contributes_its_worst_mount_once_before_ranking():
    from kedalion.sim.registration_envelope import seed_ranks

    values = np.array([[0.01, 0.04], [0.02, 0.03], [0.05, 0.01]])
    np.testing.assert_array_equal(seed_ranks(values), [0.03, 0.04, 0.05])
    with pytest.raises(ValueError):
        seed_ranks([[0.01, -0.02]])


def test_compensate_only_moving_families_and_keep_zero_margin_unresolved():
    from kedalion.sim.registration_envelope import admissible

    margins = {"inter_arm": 0.021, "gripper_gripper": 0.022, "table_link": 0.001, "table_jaw": 0.15}
    assert admissible(margins, 0.02, False)
    assert not admissible(margins, 0.021, False)
    assert not admissible({**margins, "table_jaw": 0.0}, 0.0, False)
    assert not admissible(margins, 0.0, True)
