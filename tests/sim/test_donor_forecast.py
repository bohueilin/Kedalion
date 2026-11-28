"""One-decision donor forecasts and the frozen temporal subgroups for simulation."""

import numpy as np
import pytest


def test_causal_forecast_is_unchanged_until_observed_paths_diverge():
    from kedalion.sim.donor_forecast import DonorForecast

    a, b = DonorForecast("causal_velocity"), DonorForecast("causal_velocity")
    past = np.array([[0.0, 0, 0], [1.0, 0, 0]])
    now = np.array([[0.0, 3, 0], [2.0, 0, 0]])
    next_a = np.array([[0, 6.0, 0], [3.0, 0, 0]])
    next_b = np.array([[0, 0.0, 0], [1.0, 0, 0]])
    for p in [a, b]:
        np.testing.assert_equal(p.predict(past), np.zeros_like(past))
        np.testing.assert_equal(p.predict(now), now - past)
    np.testing.assert_equal(a.predict(next_a), next_a - now)
    np.testing.assert_equal(b.predict(next_b), next_b - now)
    assert not np.array_equal(next_a - now, next_b - now)
    with pytest.raises(ValueError, match="causal"):
        DonorForecast("privileged_next")


@pytest.mark.parametrize(
    "name,sgn", [("current", 0), ("causal_velocity", 1), ("reversed_velocity", -1)]
)
def test_signed_evidence_mutation_and_episode_warmup(name, sgn):
    from kedalion.sim.donor_forecast import DonorForecast

    row = np.zeros((2, 3))
    start = row.copy()
    predictor = DonorForecast(name)
    np.testing.assert_equal(predictor.predict(row), np.zeros_like(row))
    row[0, :] = [1, 2, 3]  # Caller mutation cannot rewrite recorded history.
    row[1, :] = -row[0, :]
    np.testing.assert_equal(predictor.predict(row), sgn * (row - start))
    predictor.reset()
    np.testing.assert_equal(predictor.predict(row), np.zeros_like(row))


def test_invalid_measurement_cannot_poison_the_last_received_state():
    from kedalion.sim.donor_forecast import DonorForecast

    prediction = DonorForecast("causal_velocity")
    prediction.predict(np.zeros((2, 3)))
    for invalid in [np.ones(3), np.ones((0, 3)), np.full((2, 3), np.nan), np.ones((3, 3))]:
        with pytest.raises(ValueError):
            prediction.predict(invalid)
    np.testing.assert_equal(prediction.predict(np.ones((2, 3))), np.ones((2, 3)))


@pytest.mark.parametrize(
    "shape,nturn,ndwell",
    [("sine", 2, 0), ("triangle", 2, 0), ("dwell", 4, 16), ("harmonics", 10, 0)],
)
def test_subset_denominators_and_overlaps_are_explicit(shape, nturn, ndwell):
    from kedalion.sim.donor_forecast import decision_masks

    result = decision_masks(shape)
    assert set(result) == {"all", "first", "with_history", "turn_boundary", "dwell_only", "other"}
    assert all(v.dtype == bool and v.shape == (32,) for v in result.values())
    assert [
        int(result[k].sum())
        for k in ["all", "first", "with_history", "turn_boundary", "dwell_only"]
    ] == [32, 1, 31, nturn, ndwell]
    np.testing.assert_equal(result["first"], ~result["with_history"])
    np.testing.assert_equal(
        result["other"], ~(result["first"] | result["turn_boundary"] | result["dwell_only"])
    )
    assert int((result["turn_boundary"] & result["dwell_only"]).sum()) == (
        2 if shape == "dwell" else 0
    )
