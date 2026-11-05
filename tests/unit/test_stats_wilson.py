"""Wilson 95 % intervals against appendix Table 7b (rows k/n -> [low, high], width in pp)."""

import pytest

from kedalion.stats import wilson_interval

# (k, n, low, high, width_pp) exactly as printed in Table 7b, except the 45/50 width (see below).
TABLE_7B_WILSON = [
    (5, 10, 0.237, 0.763, 52.7),
    (8, 10, 0.490, 0.943, 45.3),
    (9, 10, 0.596, 0.982, 38.6),
    (10, 10, 0.722, 1.000, 27.8),
    (15, 20, 0.531, 0.888, 35.7),
    (16, 20, 0.584, 0.919, 33.5),
    (18, 20, 0.699, 0.972, 27.3),
    (21, 30, 0.521, 0.833, 31.2),
    (27, 30, 0.744, 0.965, 22.2),
    # Table 7b prints 17.1 pp for 45/50: that is 0.957 - 0.786 from the rounded endpoints.
    # The unrounded width is 17.01 pp, so 17.0 is the computed vector.
    (45, 50, 0.786, 0.957, 17.0),
]


@pytest.mark.parametrize(("k", "n", "low", "high", "width_pp"), TABLE_7B_WILSON)
def test_wilson_matches_table_7b(k: int, n: int, low: float, high: float, width_pp: float) -> None:
    lo, hi = wilson_interval(k, n)
    assert round(lo, 3) == low
    assert round(hi, 3) == high
    assert round((hi - lo) * 100, 1) == width_pp


def test_wilson_unrounded_8_of_10() -> None:
    lo, hi = wilson_interval(8, 10)
    assert lo == pytest.approx(0.490162, abs=1e-6)
    assert hi == pytest.approx(0.943318, abs=1e-6)


def test_wilson_45_of_50_rounded_endpoints_give_the_printed_width() -> None:
    lo, hi = wilson_interval(45, 50)
    assert round((round(hi, 3) - round(lo, 3)) * 100, 1) == 17.1


def test_wilson_is_clamped_to_unit_interval() -> None:
    assert wilson_interval(0, 10)[0] == 0.0
    assert wilson_interval(10, 10)[1] == 1.0


@pytest.mark.parametrize(("k", "n"), [(1, 0), (-1, 10), (11, 10)])
def test_wilson_rejects_impossible_counts(k: int, n: int) -> None:
    with pytest.raises(ValueError, match="0 <= k <= n"):
        wilson_interval(k, n)
