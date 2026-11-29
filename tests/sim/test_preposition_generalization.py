import numpy as np

from kedalion.sim.preposition_actuators import GeometrySample


def test_early_failure_retains_its_pose_and_no_later_points_are_evaluated():
    from kedalion.sim.preposition_generalization import screen

    q = np.arange(5, dtype=float)[:, None]
    seen = []

    def check(z):
        i = int(z[0])
        seen.append(i)
        return GeometrySample(
            "OK" if i < 2 else "HOLD",
            (0.06, 0.08, 0.08, 0.03 if i == 2 else 0.06),
            (0, 0, 0),
            (),
            (),
        )

    result, raw = screen(q, check, [0.04] * 4)
    assert seen == [0, 1, 2] and np.array_equal(raw["qpos"], q[:3])
    assert not result["complete"] and result["first_denied"] == 2
    assert result["margin_m"] < 0 and result["first_witness"]["response"] == "HOLD"


def test_native_contact_blocks_a_positive_geometry_margin():
    from kedalion.sim.preposition_generalization import screen

    def check(q):
        return GeometrySample("SLOW", (0.06,) * 4, (1, 0, 0), (), ())

    result, raw = screen(np.zeros((2, 2)), check, [0.04] * 4)
    assert not result["complete"] and result["margin_m"] > 0
    assert raw["native_counts"].tolist() == [[1, 0, 0]]


def test_ranking_uses_fine_geometry_then_branch_and_frozen_order_only():
    from kedalion.sim.preposition_generalization import winner

    choices = [(1, 1, 0.005), (0, 1, 0.005), (0, 0, 0.004), (4, 2, 0.006)]
    assert winner(choices) == (4, 2)
    assert winner(choices[:-1]) == (0, 1)
    assert winner([(0, 2, 0.005), (0, 1, 0.005)]) == (0, 1)
    assert winner([]) is None


def test_rotation_denominator_keeps_mixed_tip_results_in_one_cluster():
    from kedalion.sim.preposition_generalization import rotation_counts

    rows = [(260, 1, True), (260, 2, False), (271, 1, True)]
    assert rotation_counts(rows) == {
        "rotations": 2,
        "all_tips": 1,
        "any_tip": 2,
        "tip_cases": 3,
        "tip_successes": 2,
    }
