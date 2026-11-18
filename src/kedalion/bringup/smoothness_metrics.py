"""Table 7d primary trajectory smoothness on a uniform grid of measured speed samples."""

from __future__ import annotations

import numpy as np

SAMPLE_HZ = 30  # Design §3.5 logging cadence.
SPECTRAL_LIMIT_HZ = 10  # Table 7d: 20 pi rad/s.
SPECTRAL_FRACTION = 0.05  # Table 7d: normalized spectral amplitude.
ONSET_DIVISOR = 20  # Table 7d: onset and offset at 5% of local peak speed.
MIN_MOVEMENT_NS = 300_000_000  # Table 7d: 0.3 s.


def sparc(speed: np.ndarray) -> tuple[float, float]:
    """Discrete negative spectral arc length and the last included frequency in Hz.

    The v1 convention samples the finite-duration spectrum on a twice-length FFT
    grid, selects the last above-threshold bin in the permitted frequency band and
    integrates chord lengths in normalized frequency and normalized magnitude.
    """
    v = np.asarray(speed, dtype=float)
    if v.ndim != 1 or not v.size or not np.isfinite(v).all() or np.any(v < 0) or max(v) <= 0:
        raise ValueError("SPARC requires a finite nonnegative speed profile with nonzero DC")
    size = 2 * len(v)
    last_in_band = (size * SPECTRAL_LIMIT_HZ) // SAMPLE_HZ
    amplitude = np.abs(np.fft.rfft(v / v.max(), n=size))
    amplitude /= amplitude[0]
    eligible = np.flatnonzero(amplitude[: last_in_band + 1] >= SPECTRAL_FRACTION)
    last = int(eligible[-1])
    if last == 0:
        raise ValueError("SPARC cutoff has no positive frequency bin")
    return -float(np.hypot(1 / last, np.diff(amplitude[: last + 1])).sum()), last * SAMPLE_HZ / size


def _peaks(v: np.ndarray, *, include_endpoints: bool = True) -> np.ndarray:
    """First index of each maximal plateau strictly higher than both adjacent plateaus."""
    if not len(v):
        return np.array([], dtype=int)
    starts = np.r_[0, np.flatnonzero(v[1:] != v[:-1]) + 1]
    levels = v[starts]
    peaks = (levels > np.r_[-np.inf, levels[:-1]]) & (levels > np.r_[levels[1:], -np.inf])
    if not include_endpoints:
        peaks[0] = peaks[-1] = False
    return starts[peaks]


def peak_count(v: np.ndarray) -> int:
    """Count only two-sided local maxima. A top cut off by an endpoint is censored."""
    return len(_peaks(v, include_endpoints=False))


def movements(speed: np.ndarray) -> list[tuple[int, int]]:
    """Half-open speed sample spans, trimmed to the 5% crossings of each bout.

    Separate neighboring speed peaks at their first deepest trough when it falls
    below 5% of the higher peak. Each resulting bout is trimmed against its own
    maximum, so a slow return movement retains its own onset and offset.
    """
    v = np.asarray(speed, dtype=float)
    if v.ndim != 1 or not np.isfinite(v).all() or np.any(v < 0):
        raise ValueError("movement detection needs finite nonnegative speed")
    peaks = _peaks(v)
    boundaries = [0]
    for left, right in zip(peaks[:-1], peaks[1:], strict=True):
        trough = left + int(np.argmin(v[left : right + 1]))
        if v[trough] < max(v[left], v[right]) / ONSET_DIVISOR:
            boundaries.append(trough)
    boundaries.append(len(v))
    spans = []
    for start, stop in zip(boundaries[:-1], boundaries[1:], strict=True):
        group = v[start:stop]
        if not len(group) or group.max() == 0:
            continue
        active = np.flatnonzero(group >= group.max() / ONSET_DIVISOR)
        spans.append((int(start + active[0]), int(start + active[-1] + 1)))
    return spans
