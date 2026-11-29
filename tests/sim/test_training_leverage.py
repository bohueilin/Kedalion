import numpy as np
import pytest


def test_training_score_is_hat_diagonal_and_preserves_duplicate_ranks():
    from kedalion.sim.training_leverage import TrainingLeverage

    x = np.array([[1.0, -1.0], [1.0, 0.0], [1.0, 0.0], [1.0, 1.0]])
    fitted = TrainingLeverage.fit(x)
    expected = np.diag(x @ np.linalg.inv(x.T @ x) @ x.T)
    np.testing.assert_allclose(fitted.score(x), expected)
    np.testing.assert_allclose(fitted.sorted_training, np.sort(expected))
    assert len(fitted.sorted_training) == len(x)
    assert fitted.score([[1.0, 3.0]])[0] > max(expected)
    with pytest.raises(ValueError, match="rank"):
        TrainingLeverage.fit(np.ones((5, 2)))
    for bad in ([[1.0]], [[np.nan, 0.0]]):
        with pytest.raises(ValueError, match="feature"):
            fitted.score(bad)


def test_rank_curve_counts_strict_ties_before_same_late_misses_and_nuisance():
    from kedalion.sim.training_leverage import rank_curve

    scores = np.array(
        [[2.0, 0, 0], [0, 2, 0], [0, 0, 2], [1, 1, 1], [0, 0, 2], [0, 0, 2], [0, 0, 1]]
    )
    clip = np.zeros_like(scores, dtype=bool)
    clip[:4, 1] = True
    better = np.array([False, False, False, False, True, False, True])
    curve = rank_curve(scores, clip, better, np.array([0.0, 1.0, 1.0, 2.0]))
    np.testing.assert_equal(curve["threshold"], [0.0, 1.0, 2.0])
    np.testing.assert_equal(curve["training_rank"], [1, 3, 4])
    assert {
        k: int(curve[k][1])
        for k in (
            "before",
            "same",
            "late",
            "miss",
            "nuisance",
            "nuisance_beating_fixed",
            "unflagged_without_clip",
        )
    } == {
        "before": 1,
        "same": 1,
        "late": 1,
        "miss": 1,
        "nuisance": 2,
        "nuisance_beating_fixed": 1,
        "unflagged_without_clip": 1,
    }
    assert curve["miss"][2] == 4 and curve["unflagged_without_clip"][2] == 3
    with pytest.raises(ValueError, match="aligned"):
        rank_curve(scores, clip[:-1], better, np.array([1.0]))


def test_fallback_latches_each_path_only_after_strict_exceedance():
    from kedalion.sim.training_leverage import FixedOpeningFallback

    f = FixedOpeningFallback(2.0)
    q = np.array([[3.0, 2.0, 1.0], [1.0, 1.0, 1.0]])
    drift = q + 1.0
    request = np.ones_like(q) * 0.1
    np.testing.assert_array_equal(f.apply(np.array([2.0, 2.0]), q, request), request)
    out = f.apply(np.array([2.1, 1.0]), drift, request)
    np.testing.assert_array_equal(out[0], [-1.0] * 3)
    np.testing.assert_array_equal(out[1], request[1])
    assert f.active.tolist() == [True, False]
    out = f.apply(np.array([0.0, 3.0]), drift + 0.5, request)
    np.testing.assert_array_equal(out, np.full_like(out, -1.5))
    assert f.active.all()


def test_numerical_overflow_refuses_an_unmeasurable_feature_row():
    from kedalion.sim.training_leverage import TrainingLeverage

    fitted = TrainingLeverage.fit(np.eye(2))
    with pytest.raises(ValueError, match="nonfinite leverage"):
        fitted.score([[1e300, 1e300]])
