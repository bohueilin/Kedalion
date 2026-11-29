import numpy as np
import pytest


def block(group, n=3):
    from kedalion.sim.visited_state_labels import LabelledVisits

    ids = np.array([(2 * group + sign, t) for sign in (0, 1) for t in range(n)])
    x = np.column_stack([np.ones(len(ids)), ids[:, 1].astype(float)])
    y = x @ np.array([[1, -2, 3], [2, 3, -1]])
    return LabelledVisits([group], n, ids, x, y)


def test_fit_uses_every_original_row_and_preserves_receiver_target_units():
    from kedalion.sim.visited_state_labels import fit_visited

    fit = fit_visited([block(0), block(4)], evaluation_groups=[10, 11])
    assert fit["rows_per_source"] == [6, 6]
    assert fit["rank"] == 2
    np.testing.assert_allclose(fit["coefficients"], [[1, -2, 3], [2, 3, -1]], atol=1e-14)


@pytest.mark.parametrize(
    "fault", ["overlap", "evaluation", "reverse", "absent", "nonfinite", "width", "tick"]
)
def test_refuses_leakage_incomplete_twins_or_malformed_labels(fault):
    from dataclasses import replace

    from kedalion.sim.visited_state_labels import fit_visited

    first, second = block(0), block(1)
    holdout = [8]
    if fault == "overlap":
        second = block(0)
    elif fault == "evaluation":
        holdout = [1]
    elif fault == "reverse":
        second = replace(second, episode_frame=second.episode_frame[::-1])
    elif fault == "absent":
        second = replace(second, groups=[1, 2])
    elif fault == "width":
        second = replace(second, features=second.features[:, :1])
    elif fault == "tick":
        second = replace(second, ticks=2)
    else:
        y = second.teacher_deg.copy()
        y[1, 0] = np.nan
        second = replace(second, teacher_deg=y)
    with pytest.raises(ValueError):
        fit_visited([first, second], evaluation_groups=holdout)
