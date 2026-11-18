"""Independent spectral and segmentation oracles for the Table 7d primary metric."""

import math

import numpy as np
import pytest


def test_flat_impulse_spectrum_has_unit_arc_across_the_ten_hz_band():
    from kedalion.bringup.smoothness_metrics import sparc

    speed = np.zeros(30)
    speed[10] = 2.5
    score, cutoff = sparc(speed)
    assert cutoff == 10.0
    assert score == pytest.approx(-1.0)


def test_rectangular_pulse_agrees_with_analytic_sinc_and_cutoff():
    from kedalion.bringup.smoothness_metrics import sparc

    n = 15
    # The DTFT of n consecutive unit samples divided by its DC value.
    freq = np.arange(11, dtype=float)  # the documented 2*n lattice, fs = 30 Hz
    amplitude = np.ones_like(freq)
    for i, f in enumerate(freq[1:], 1):
        w = 2 * math.pi * f / 30
        amplitude[i] = abs(math.sin(n * w / 2) / (n * math.sin(w / 2)))
    last = max(i for i, magnitude in enumerate(amplitude) if magnitude >= 0.05)
    expected = -sum(
        math.hypot(1 / last, amplitude[i] - amplitude[i - 1]) for i in range(1, last + 1)
    )
    assert last == 9
    assert sparc(np.full(n, 7.0)) == pytest.approx((expected, freq[last]))


@pytest.mark.parametrize("speed", [[], [0, 0, 0], [1, -1], [1, float("nan")]])
def test_sparc_refuses_an_undefined_speed_spectrum(speed):
    from kedalion.bringup.smoothness_metrics import sparc

    with pytest.raises(ValueError):
        sparc(speed)


def test_zero_speed_and_deep_valley_split_slow_and_fast_bouts_before_local_five_percent_trim():
    from kedalion.bringup.smoothness_metrics import movements

    v = np.array([0, 0.01, 2, 4, 4, 2, 0.1, 0.001, 0.1, 0.2, 0.2, 0.01, 0, 0])
    assert movements(v) == [(2, 6), (8, 12)]  # half-open speed sample indices


def test_distinct_interior_peaks_flat_tops_once_and_endpoints_censored():
    from kedalion.bringup.smoothness_metrics import peak_count

    assert peak_count(np.array([1, 3, 3, 1, 2, 1])) == 2
    assert peak_count(np.array([3, 3, 2, 1])) == 0
    assert peak_count(np.ones(10)) == 0


def test_exact_ten_hz_bin_is_in_band_when_floating_fft_lattice_rounds_it_up():
    from kedalion.bringup.smoothness_metrics import sparc

    signal = np.zeros(69)
    signal[17] = 1
    score, cutoff = sparc(signal)
    assert score == pytest.approx(-1)
    assert cutoff == 10
