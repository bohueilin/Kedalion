import pytest


def score(rows):
    return {
        "groups": len(rows),
        "episodes": 2 * len(rows),
        "steps": 4 * len(rows),
        "per_group_next_mean_mm": [{"group": g, "mm": v} for g, v in rows],
    }


def test_group_pairing_uses_ids_and_reports_control_minus_informed_error():
    from kedalion.sim.imitation_group_contrast import matched_group_errors

    s = matched_group_errors(score([(3, 2), (7, 6), (5, 9)]), score([(7, 3), (5, 9), (3, 9)]))
    assert s["groups"] == 3 and s["episodes"] == 6 and s["steps"] == 12
    assert s["control_minus_reference_mm"] == {3: 7.0, 5: 0.0, 7: -3.0}
    assert s["mean_difference_mm"] == pytest.approx(4 / 3)
    assert (s["control_higher_groups"], s["equal_groups"], s["control_lower_groups"]) == (1, 1, 1)


@pytest.mark.parametrize(
    "other",
    [
        score([(3, 2), (3, 1)]),
        score([(3, 2), (8, 1)]),
        score([(3, -1), (7, 4)]),
        score([(3, float("nan")), (7, 4)]),
        score([(3, 2), (7, 1)]) | {"steps": 9},
        score([(3, 2), (7, 1)]) | {"episodes": 3},
    ],
)
def test_refuses_mixed_groups_or_denominators(other):
    from kedalion.sim.imitation_group_contrast import matched_group_errors

    with pytest.raises(ValueError):
        matched_group_errors(score([(3, 1), (7, 4)]), other)
