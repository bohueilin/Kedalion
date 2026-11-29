import numpy as np
import pytest


def demo():
    gen = np.random.default_rng(805)
    q = gen.normal(size=(8, 8, 6)).astype(np.float32)
    q[:, :, 4] = 2
    return q


def test_training_only_moments_and_current_joint_major_products():
    from kedalion.sim.posture_interactions import PostureTerms

    q = demo()
    q[:, -1] = 1000
    terms = PostureTerms.from_observations(q, recent=True, opening=True)
    rows = q[:, :-1].astype(float)
    np.testing.assert_array_equal(terms.mean, rows.reshape(-1, 6).mean(0))
    normal = rows.reshape(-1, 6).std(0)
    normal[normal == 0] = 1
    np.testing.assert_array_equal(terms.scale, normal)
    base = np.arange(2 * 19, dtype=float).reshape(2, 19)
    got = terms.expand(base)
    np.testing.assert_array_equal(got[:, :19], base)
    for i in range(6):
        z = (base[:, 1 + i] - terms.mean[i]) / terms.scale[i]
        for j in range(6):
            np.testing.assert_array_equal(got[:, 19 + i * 6 + j], z * base[:, 7 + j])
            np.testing.assert_array_equal(got[:, 55 + i * 6 + j], z * base[:, 13 + j])


@pytest.mark.parametrize(
    "recent,opening", [(False, False), (True, False), (False, True), (True, True)]
)
def test_same_map_fits_and_executes_from_only_observed_float32_postures(recent, opening):
    from kedalion.sim.observed_history_policy import ObservedHistoryPolicy, fit_observed_feedback
    from kedalion.sim.posture_interactions import PostureTerms

    q = demo()
    terms = PostureTerms.from_observations(q, recent=recent, opening=opening)
    fit = fit_observed_feedback(q, history=True, initial=True, posture_terms=terms)
    assert fit["coefficients"].shape == (19 + 36 * (int(recent) + int(opening)), 6)
    if not recent and not opening:
        ordinary = fit_observed_feedback(q, history=True, initial=True)
        np.testing.assert_array_equal(fit["coefficients"], ordinary["coefficients"])
    policy = ObservedHistoryPolicy(
        fit["coefficients"], history=True, initial=True, posture_terms=terms
    )
    for t in range(3):
        rad = np.deg2rad(q[:, t].astype(float))
        command = policy({"paired": rad})
        state = q[:, t].astype(float)
        last = q[:, max(0, t - 1)].astype(float)
        base = np.column_stack([np.ones(len(q)), state, state - last, q[:, 0] - state])
        features = terms.expand(base)
        np.testing.assert_array_equal(policy.issue_features[-1], features)
        np.testing.assert_allclose(command, np.deg2rad(features @ fit["coefficients"][:, 3:]))


def test_rejects_incomplete_history_or_unusable_scale_training_input():
    from kedalion.sim.observed_history_policy import ObservedHistoryPolicy, fit_observed_feedback
    from kedalion.sim.posture_interactions import PostureTerms

    q = demo()
    terms = PostureTerms.from_observations(q, recent=True, opening=False)
    with pytest.raises(ValueError, match="history"):
        fit_observed_feedback(q, history=True, initial=False, posture_terms=terms)
    with pytest.raises(ValueError, match="history"):
        ObservedHistoryPolicy(np.zeros((55, 6)), history=False, initial=True, posture_terms=terms)
    with pytest.raises(ValueError, match="posture"):
        terms.expand(np.ones((2, 18)))
    for bad in (q.astype(float), q[:, :1], np.full_like(q, np.nan)):
        with pytest.raises(ValueError, match="training"):
            PostureTerms.from_observations(bad, recent=False, opening=True)
