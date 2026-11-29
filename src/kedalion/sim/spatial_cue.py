"""Learn a spatial image feature for the simulated follow/mirror decision."""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view


def _histories(values):
    q = np.asarray(values, dtype=float)
    if q.ndim != 3 or q.shape[1:] != (2, 6) or not len(q) or not np.isfinite(q).all():
        raise ValueError("expected nonempty finite two-pose, six-coordinate histories")
    return q


def _state_matrix(q, mean, scale):
    opening = (q[:, 0] - mean) / scale
    movement = np.rad2deg(q[:, 1, :3] - q[:, 0, :3])
    interactions = (opening[:, :, None] * movement[:, None, :]).reshape(len(q), 18)
    return np.column_stack((np.ones(len(q)), opening, movement, interactions))


def _orientations(patches):
    for rotation in range(4):
        rotated = np.rot90(patches, rotation, axes=(-2, -1))
        yield rotated
        yield np.flip(rotated, axis=-1)


@lru_cache(maxsize=1)
def _binary_patterns():
    bits = 2 ** np.arange(9)
    patterns = ((np.arange(512)[:, None] & bits) != 0).reshape(512, 3, 3)
    codes = [p.reshape(512, 9) @ bits for p in _orientations(patterns)]
    return bits, patterns.reshape(512, 9).astype(float), codes


def _patch_counts(images, batch_size):
    """Group identical windows to evaluate the same valid convolution at lower CPU cost."""
    images = np.asarray(images)
    if images.dtype != np.uint8 or images.shape != (batch_size, 48, 64):
        raise ValueError("expected one 48 by 64 uint8 grayscale crop per history")
    delta = np.abs(images.astype(np.int16) - images[:, :1, :1])
    peaks = np.maximum(1, delta.max(axis=(1, 2), keepdims=True))
    if np.all((delta == 0) | (delta == peaks)):
        bits, patterns, transforms = _binary_patterns()
        counts = np.zeros((batch_size, 512))
        for i, pixels in enumerate(delta != 0):
            windows = sliding_window_view(pixels, (3, 3)).reshape(-1, 9)
            hist = np.bincount(windows @ bits, minlength=512)
            for transform in transforms:
                counts[i] += hist[transform]
        counts[:, 0] = 0
        active = np.any(counts != 0, axis=0)
        return patterns[active], counts[:, active] / 72.0

    # The same pooling contract applies to antialiased or multilevel crops.
    bank, rows = {}, []
    for im in delta / peaks:
        windows = sliding_window_view(im, (3, 3)).reshape(-1, 9)
        windows = windows[np.any(windows, axis=1)]
        unique, freq = np.unique(windows, axis=0, return_counts=True)
        row = {}
        for oriented in _orientations(unique.reshape(-1, 3, 3)):
            for value, count in zip(oriented.reshape(-1, 9), freq, strict=True):
                key = tuple(value)
                idx = bank.setdefault(key, len(bank))
                row[idx] = row.get(idx, 0) + count
        rows.append(row)
    counts = np.zeros((batch_size, len(bank)))
    for i, row in enumerate(rows):
        for j, count in row.items():
            counts[i, j] = count
    return np.array(list(bank)).reshape(-1, 9), counts / 72.0


@dataclass(frozen=True)
class SpatialCueFit:
    kernels: np.ndarray
    bias: np.ndarray
    readout: np.ndarray
    offset: np.ndarray
    state_weights: np.ndarray
    mean: np.ndarray
    scale: np.ndarray

    def _pooled(self, patterns, counts):
        pre = np.einsum("pi,ki->pk", patterns, self.kernels.reshape(-1, 9)) + self.bias
        return np.einsum("np,pk->nk", counts, np.maximum(pre, 0) - np.maximum(self.bias, 0)), pre

    def predict(self, histories, images):
        q = _histories(histories)
        state = _state_matrix(q, self.mean, self.scale)
        patches, counts = _patch_counts(images, len(q))
        pooled, _ = self._pooled(patches, counts)
        cue = np.einsum("nk,k->n", pooled, self.readout) + self.offset
        out = (np.einsum("ni,im->nm", state, self.state_weights)) * cue[:, None]
        if not np.isfinite(out).all():
            raise ValueError("nonfinite spatial action prediction")
        return out

    @classmethod
    def fit(cls, histories, images, targets_deg, *, updates=800, seed=1904):
        """Fit from original three-joint increments. The optimizer never receives a cue label."""
        q = _histories(histories)
        y = np.asarray(targets_deg, dtype=float)
        if y.shape != (len(q), 3) or not np.isfinite(y).all():
            raise ValueError("expected finite, aligned three-joint action targets")
        if not isinstance(updates, int) or updates < 0:
            raise ValueError("expected a nonnegative integer update count")
        mean, scale = q[:, 0].mean(axis=0), q[:, 0].std(axis=0)
        scale[scale == 0] = 1.0
        x = _state_matrix(q, mean, scale)
        patterns, counts = _patch_counts(images, len(q))
        rng = np.random.default_rng(seed)
        kernels = rng.normal(0, 1 / 3, (8, 3, 3))
        bias = rng.normal(0, 0.1, 8)
        readout = rng.normal(0, 1 / np.sqrt(8), 8)
        offset = np.array(0.0)
        weights = rng.normal(0, 0.1, (x.shape[1], 3))
        params = [kernels, bias, readout, offset, weights]
        model = cls(*params, mean, scale)
        m, v = ([np.zeros_like(p) for p in params] for _ in range(2))
        losses = []
        for step in range(updates + 1):
            pooled, pre = model._pooled(patterns, counts)
            cue = np.einsum("nk,k->n", pooled, readout) + offset
            action = np.einsum("ni,im->nm", x, weights)
            residual = action * cue[:, None] - y
            loss = np.mean(residual**2)
            if not np.isfinite(loss):
                raise ValueError("nonfinite spatial training loss")
            losses.append(float(loss))
            if step == updates:
                break
            derivative = 2 * residual / y.size
            dcue = np.sum(derivative * action, axis=1)
            windows = np.einsum("np,n->p", counts, dcue)[:, None] * readout
            dpre = windows * (pre > 0)
            gradients = [
                (np.einsum("pk,pi->ki", dpre, patterns)).reshape(kernels.shape),
                (dpre - windows * (bias > 0)).sum(axis=0),
                np.einsum("nk,n->k", pooled, dcue),
                dcue.sum(),
                np.einsum("ni,nm,n->im", x, derivative, cue),
            ]
            for p, first, second, grad in zip(params, m, v, gradients, strict=True):
                first[...] = 0.9 * first + 0.1 * grad
                second[...] = 0.999 * second + 0.001 * grad**2
                corrected = first / (1 - 0.9 ** (step + 1))
                variance = second / (1 - 0.999 ** (step + 1))
                p -= 0.01 * corrected / (np.sqrt(variance) + 1e-8)
        return model, np.asarray(losses)
