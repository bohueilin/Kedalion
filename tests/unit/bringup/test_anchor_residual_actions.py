"""The study's residual label uses one current anchor for every native action horizon."""

import numpy as np
import pytest


def fixture():
    q = np.tile(np.arange(12, dtype=np.float32), (2, 1))
    q[1] += 50
    delta = np.broadcast_to(np.arange(1, 5, dtype=np.float32)[None, :, None], (2, 4, 12)).copy()
    delta[:, :, 5] = 0
    std = np.ones(12, dtype=np.float32) * 2
    std[5] = 0
    return q, q[:, None] + delta, std


def test_anchor_residual_roundtrip_uses_original_degrees_and_jaw_percentage():
    from kedalion.bringup.anchor_residual_actions import decode_residual, encode_residual

    q, y, s = fixture()
    unchanged = (q.copy(), y.copy(), s.copy())
    r = encode_residual(q, y, s, 1e-8)
    np.testing.assert_array_equal(r[:, :, [0, 6, 11]], (y - q[:, None])[:, :, [0, 6, 11]] / 2)
    assert np.all(r[:, :, 5] == 0) and r.dtype == np.float32
    np.testing.assert_array_equal(decode_residual(q, r, s, 1e-8), y)
    np.testing.assert_array_equal(
        decode_residual(q, np.zeros_like(r), s, 1e-8), np.broadcast_to(q[:, None], y.shape)
    )
    np.testing.assert_array_equal(
        decode_residual(q[::-1], r, s, 1e-8) - y, np.broadcast_to((q[::-1] - q)[:, None], y.shape)
    )
    for actual, expected in zip((q, y, s), unchanged, strict=True):
        assert np.array_equal(actual, expected)


@pytest.mark.parametrize(
    "change", ["state", "features", "joint_scale", "overflow", "eps", "nan", "precision", "empty"]
)
def test_missing_or_ambiguous_action_contract_refuses(change):
    from kedalion.bringup.anchor_residual_actions import encode_residual

    q, y, s = fixture()
    eps = 1e-8
    if change == "state":
        q = q[:1]
    if change == "features":
        y = y[:, :, :11]
    if change == "joint_scale":
        s[0] = -1
    if change == "overflow":
        s[0] = 0
        y[:, :, 0] = np.finfo(np.float32).max
    if change == "eps":
        eps = 0
    if change == "nan":
        q[0, 1] = np.nan
    if change == "precision":
        y = y.astype(np.float64)
    if change == "empty":
        y = y[:, :0]
    with pytest.raises(ValueError):
        encode_residual(q, y, s, eps)
