"""Paired interventions on the two simulated SO-101 gripper frames."""

import numpy as np
import pytest

from kedalion.sim.model import bimanual_model, load_arm


@pytest.fixture(scope="module")
def models(so101_xml):
    offset = (0.0, -0.4, 0.0)
    return bimanual_model(so101_xml, offset), load_arm(so101_xml), offset


def test_named_model_coordinates_and_independent_frames_agree_at_both_alternatives(models):
    from kedalion.sim.bimanual_alignment import alignment_pairs, independent_displacement

    two, one, offset = models
    groups = alignment_pairs(two, [4, 0], seed_base=88700)
    assert [g.group_id for g in groups] == [4, 0]
    for g in groups:
        assert g.donor.shape == (2, 6) and g.receiver.shape == (6,)
        assert g.target.shape == (2, 3)
        assert g.donor[0, 0] < g.donor[1, 0]
        np.testing.assert_array_equal(g.donor[0, 1:], g.donor[1, 1:])
        for i in range(2):
            np.testing.assert_allclose(
                g.target[i],
                independent_displacement(one, g.donor[i], g.receiver, offset),
                atol=2e-15,
                rtol=0,
            )
        assert np.linalg.norm(g.target[1] - g.target[0]) > 0
    replay = alignment_pairs(two, [0], seed_base=88700)[0]
    np.testing.assert_array_equal(replay.donor, groups[-1].donor)
    np.testing.assert_array_equal(replay.receiver, groups[-1].receiver)


def test_receiver_base_translation_has_equal_opposite_target_effect(so101_xml, models):
    from kedalion.sim.bimanual_alignment import alignment_pairs

    normal, _, offset = models
    delta = np.array([0.02, -0.01, 0.015])
    shifted = bimanual_model(so101_xml, np.asarray(offset) + delta)
    a = alignment_pairs(normal, [17], seed_base=88700)[0]
    b = alignment_pairs(shifted, [17], seed_base=88700)[0]
    np.testing.assert_array_equal(a.receiver, b.receiver)
    np.testing.assert_array_equal(a.donor, b.donor)
    np.testing.assert_allclose(b.target - a.target, np.tile(-delta, (2, 1)), atol=2e-15, rtol=0)


def test_ambiguity_floor_attained_at_midpoint_and_swap_costs_full_span():
    from kedalion.sim.bimanual_alignment import ambiguity

    # Per-twin oracle displacement in metres, with one target gap 10 mm and one 40 mm.
    truth = np.array([[[0, 0, 0], [0.006, 0.008, 0]], [[0.01, 0, 0], [0.01, 0, 0.04]]])
    metrics = ambiguity(truth)
    assert metrics["half_separation_mm"] == pytest.approx([5.0, 20.0])
    assert metrics["receiver_only_mean_euclidean_floor_mm"] == pytest.approx(12.5)
    assert metrics["receiver_only_rms_euclidean_floor_mm"] == pytest.approx(np.sqrt(212.5))
    assert metrics["swapped_donor_mean_euclidean_mm"] == pytest.approx(25.0)


def test_whole_group_split_precedes_any_fitting_and_heldout_mutation_cannot_refit(models):
    from dataclasses import replace

    from kedalion.sim.bimanual_alignment import alignment_pairs, fit_and_score

    two, _, _ = models
    groups = alignment_pairs(two, range(12), seed_base=88700)
    with pytest.raises(ValueError, match="group"):
        fit_and_score(groups[:10], groups[9:])
    measured = fit_and_score(groups[:9], groups[9:])
    assert measured["train_groups"] == 9 and measured["held_out_groups"] == 3
    assert measured["held_out_examples"] == 6
    assert set(measured["predictors"]) == {"receiver_affine", "paired_affine", "paired_quadratic"}
    shifted = [replace(g, target=g.target + 0.1) for g in groups[9:]]
    refit = fit_and_score(groups[:9], shifted)
    assert all(
        p["coefficients_sha256"] == refit["predictors"][k]["coefficients_sha256"]
        for k, p in measured["predictors"].items()
    )
    assert measured["predictors"]["receiver_affine"]["mean_euclidean_mm"] >= (
        measured["ambiguity"]["receiver_only_mean_euclidean_floor_mm"] - 1e-12
    )
    assert len(measured["predictors"]["paired_affine"]["by_group"]) == 3


@pytest.mark.parametrize("ids", [[1, 1], [True], [], [-1]])
def test_invalid_group_identity_refuses(models, ids):
    from kedalion.sim.bimanual_alignment import alignment_pairs

    with pytest.raises(ValueError, match="group"):
        alignment_pairs(models[0], ids, seed_base=88700)
