import numpy as np
import pytest


def test_standoff_is_body_relative_and_preserves_the_full_rotation():
    from kedalion.sim.whole_arm_standoff import standoff_target

    p = np.array([3.0, 4.0, 0.0])
    R = np.diag([-1.0, 1.0, -1.0])
    center = np.array([0.0, 0.0, 0.0])
    origin, fixed = standoff_target(p, R, center, -2.5)
    np.testing.assert_allclose(origin, [1.5, 2.0, 0.0])
    np.testing.assert_array_equal(R, fixed)
    clean, _ = standoff_target(p, R, center, 0.0)
    np.testing.assert_array_equal(clean, p)
    with pytest.raises(ValueError, match="ray"):
        standoff_target(center, R, center, 0.058)
    with pytest.raises(ValueError):
        standoff_target(p, R, center, np.nan)


@pytest.mark.parametrize("order", ["donor_then_receiver", "receiver_then_donor", "together"])
def test_route_orders_keep_jaws_and_reach_the_same_terminal_with_nested_grids(order):
    from kedalion.sim.whole_arm_standoff import route

    za = np.zeros(12)
    za[[5, 11]] = 0.55
    qb = np.arange(12, dtype=float) / 6
    qb[[5, 11]] = 0.55
    q = route(za, qb, order, 4)
    np.testing.assert_array_equal(q[[0, -1]], np.stack((za, qb)))
    np.testing.assert_allclose(q, route(za, qb, order, 16)[::4], rtol=0, atol=1e-15)
    np.testing.assert_array_equal(q[:, [5, 11]], np.tile([0.55, 0.55], (9, 1)))
    mid = {
        "donor_then_receiver": np.r_[qb[:6], za[6:]],
        "receiver_then_donor": np.r_[za[:6], qb[6:]],
        "together": (za + qb) / 2,
    }
    np.testing.assert_array_equal(q[4], mid[order])
    altered = qb.copy()
    altered[5] += 0.1
    with pytest.raises(ValueError, match="jaw"):
        route(za, altered, order, 4)


def test_geometry_response_and_native_contacts_each_deny_a_stand_off_path():
    from kedalion.sim.whole_arm_standoff import route_score

    x = np.array([[0.08, 0.08, 0.08, 0.08], [0.07, 0.04, 0.05, 0.056], [0.045, 0.04, 0.05, 0.055]])
    z = np.zeros((3, 3), dtype=int)
    for h, n, first in [
        ([0, 0, 0], z, None),
        ([0, 4, 0], z, 1),
        ([0, 0, 0], np.array([[0, 0, 0], [0, 0, 0], [1, 0, 0]]), 2),
    ]:
        r = route_score(x, h, n, True)
        assert r["eligible"] == (first is None)
        assert r["first_denied_index"] == first
        assert r["terminal_eligible"] == (not (h[-1] or np.any(n[-1])))
    missed = route_score(x, [0, 0, 0], z, False)
    assert not missed["eligible"] and not missed["terminal_eligible"]
    assert missed["geometry_clear"] and missed["first_denied_index"] is None
