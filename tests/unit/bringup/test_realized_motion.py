import numpy as np
import pytest


def test_motion_uses_the_immediately_preceding_realized_read_on_queue_refill():
    from kedalion.bringup.causal_residual_features import ACTIVE
    from kedalion.sim.realized_motion import RealizedMotion

    sensor = RealizedMotion()
    ids = np.array([24, 25])
    x = np.arange(24, dtype=np.float32).reshape(2, 12)
    a = x.copy()
    np.testing.assert_array_equal(sensor.observe(0, ids, a), np.zeros((2, 6)))
    a[:] = 1000
    np.testing.assert_array_equal(sensor.observe(1, ids, x + 3), np.full((2, 6), 3))
    b = x.copy()
    b[:, ACTIVE] *= 2
    np.testing.assert_array_equal(sensor.observe(2, ids, b), x[:, ACTIVE] - 3)


@pytest.mark.parametrize(
    "fault", ["repeat", "skip", "reordered", "duplicate", "dtype", "size", "nan"]
)
def test_failed_or_crossed_read_does_not_advance_the_sensor(fault):
    from kedalion.sim.realized_motion import RealizedMotion

    sensor = RealizedMotion()
    ids = np.array([24, 25])
    q = np.zeros((2, 12), dtype=np.float32)
    sensor.observe(0, ids, q)
    seq, identity, data = 1, ids.copy(), q.copy()
    if fault == "repeat":
        seq = 0
    elif fault == "skip":
        seq = 2
    elif fault == "reordered":
        identity = identity[::-1]
    elif fault == "duplicate":
        identity[1] = identity[0]
    elif fault == "dtype":
        data = q.astype(float)
    elif fault == "size":
        data = q[:, :6]
    else:
        data[0, 0] = np.nan
    with pytest.raises(ValueError, match="tick|episode|reading"):
        sensor.observe(seq, identity, data)
    np.testing.assert_array_equal(sensor.observe(1, ids, q + 2), np.full((2, 6), 2))


def test_signed_identity_and_infinite_differences_refuse():
    from kedalion.sim.realized_motion import RealizedMotion

    sensor = RealizedMotion()
    rows = np.full((2, 12), np.finfo(np.float32).max, dtype=np.float32)
    with pytest.raises(ValueError, match="episode"):
        sensor.observe(0, np.array([4.0, 5.0]), rows)
    ids = np.array([4, 5])
    sensor.observe(0, ids, rows)
    with pytest.raises(ValueError, match="difference"):
        sensor.observe(1, ids, -rows)
    np.testing.assert_array_equal(sensor.observe(1, ids, rows), 0)
