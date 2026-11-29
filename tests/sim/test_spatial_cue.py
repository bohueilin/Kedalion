"""First-decision spatial cue model on generated grayscale images."""

import numpy as np
import pytest


def cards():
    one = np.full((48, 64), 16, dtype=np.uint8)
    one[10:12, 9:21] = 192
    two = np.full_like(one, 16)
    two[10:12, 9:15] = two[15:17, 9:15] = 192
    return np.stack((one, two))


def test_learned_convolution_separates_equal_ink_and_reloads():
    from kedalion.sim.spatial_cue import SpatialCueFit

    v = cards()
    np.testing.assert_array_equal(np.sort(v[0], axis=None), np.sort(v[1], axis=None))
    q = np.zeros((2, 2, 6))
    y = np.array([[1.0, -0.5, 2.0], [-1.0, 0.5, -2.0]])
    untrained, _ = SpatialCueFit.fit(q, v, y, updates=0)
    fitted, losses = SpatialCueFit.fit(q, v, y, updates=150)
    assert losses[-1] < losses[0]
    assert not np.array_equal(untrained.kernels, fitted.kernels)
    np.testing.assert_array_equal(np.sign(fitted.predict(q, v)), np.sign(y))
    duplicate = SpatialCueFit(**vars(fitted))
    np.testing.assert_array_equal(duplicate.predict(q, v), fitted.predict(q, v))
    np.testing.assert_allclose(
        duplicate.predict(q, 255 - np.roll(v, 4, axis=2)), fitted.predict(q, v)
    )
    pixels = np.asarray([np.rot90(np.pad(a[3:29, 3:29], 4)) for a in v])
    rotated = np.full_like(v, 16)
    rotated[:, 3:29, 3:29] = pixels[:, 4:-4, 4:-4]
    np.testing.assert_allclose(duplicate.predict(q, rotated), fitted.predict(q, v))


def test_forward_matches_direct_convolution_including_nonbinary_and_blank_pixels():
    from kedalion.sim.spatial_cue import SpatialCueFit

    v = np.concatenate((cards(), np.zeros((1, 48, 64), np.uint8)))
    v[0, 10, 10] = 127
    rng = np.random.default_rng(28)
    kernels = rng.normal(size=(2, 3, 3))
    model = SpatialCueFit(
        kernels=kernels,
        bias=np.array([0.4, -0.2]),
        readout=np.array([0.24, -0.5]),
        offset=np.array(-0.7),
        state_weights=np.ones((28, 3)),
        mean=np.zeros(6),
        scale=np.ones(6),
    )
    q = np.zeros((len(v), 2, 6))
    direct = []
    for image in v:
        im = np.abs(image.astype(float) - int(image[0, 0]))
        im /= max(im.max(), 1.0)
        pooled = np.zeros(2)
        for rotations in range(4):
            oriented = np.rot90(im, rotations)
            for variant in (oriented, np.fliplr(oriented)):
                patches = np.lib.stride_tricks.sliding_window_view(variant, (3, 3))
                z = np.einsum("yxij,kij->yxk", patches, kernels) + model.bias
                pooled += (np.maximum(z, 0) - np.maximum(model.bias, 0)).sum(axis=(0, 1))
        direct.append(pooled @ model.readout / 72 + model.offset)
    np.testing.assert_allclose(model.predict(q, v), np.tile(direct, (3, 1)).T, atol=1e-10)
    with pytest.raises(ValueError, match="uint8"):
        model.predict(q, v.astype(float))
    with pytest.raises(ValueError, match="finite"):
        model.predict(q * np.nan, v)


def test_finite_training_under_strict_floating_point_errors():
    from kedalion.sim.spatial_cue import SpatialCueFit

    with np.errstate(all="raise"):
        q = np.zeros((2, 2, 6))
        target = np.array([[1.0] * 3, [-1.0] * 3])
        fitted, _ = SpatialCueFit.fit(q, cards(), target, updates=3)
        assert np.isfinite(fitted.predict(q, cards())).all()
