import numpy as np
import pytest


def rows():
    g = [8, 11]
    ids = np.array([16, 17, 22, 23])
    target = np.zeros((4, 12), dtype=np.float32)
    target[[1, 3], 0] = [2, -3]
    z = np.zeros((4, 4, 12), dtype=np.float32)
    z[:, :, 0] = [0, 1, 2, 3]
    z[1, 0, 0] = 2
    # Group 11 issues an identical forecast on both counterfactual images.
    return g, ids, target, z


def test_crossover_preserves_signed_groups_units_and_tied_output():
    from kedalion.bringup.opening_crossover import summarize_opening

    g, ids, y, z = rows()
    r = summarize_opening(g, ids, y, z, z[[1, 0, 3, 2]], [True, True])
    assert r["groups"] == g and r["changed_output_groups"] == [8]
    assert r["changed_pixels"] == 2 and r["changed_output_given_changed_pixels"] == 1
    np.testing.assert_allclose(r["donor_natural_minus_swapped_mae_deg"], [-2 / 3, 0])
    assert r["donor_direction_signs"] == [1, 0]
    assert np.asarray(r["mean_abs_output_difference"]).shape == (4, 12)
    assert r["mean_abs_output_difference"][0][0] == 1
    assert r["max_abs_output_difference"][0][0] == 2


@pytest.mark.parametrize("bad", ["id", "pixels", "false_change", "swap", "truncated", "nan"])
def test_counterfactual_pair_refuses_inconsistent_evidence(bad):
    from kedalion.bringup.opening_crossover import summarize_opening

    gs, ids, y, z = rows()
    swapped = z[[1, 0, 3, 2]].copy()
    flags = [True, True]
    if bad == "id":
        ids[[0, 1]] = ids[[1, 0]]
    elif bad == "pixels":
        flags = [True]
    elif bad == "false_change":
        flags[0] = False
    elif bad == "swap":
        swapped = z.copy()
    elif bad == "truncated":
        z = z[:, :3]
    else:
        y[0, 0] = np.nan
    with pytest.raises(ValueError):
        summarize_opening(gs, ids, y, z, swapped, flags)
