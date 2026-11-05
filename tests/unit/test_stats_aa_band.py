"""A/A noise-floor band against appendix Table 7b."""

import math

import pytest

from kedalion.stats import aa_band


@pytest.mark.parametrize(("n", "band"), [(10, 0.30), (20, 0.25), (50, 0.16)])
def test_p08_percentiles_match_table_7b(n: int, band: float) -> None:
    # Table 7b: "the 95th percentile of |k1/n - k2/n| at p = 0.8 is 30 pp (n = 10), 25 pp (n = 20),
    # 16 pp (n = 50)".
    assert aa_band(0.8, n) == pytest.approx(band, abs=1e-12)


def test_p07_n20_is_the_exact_quantile_not_the_printed_normal_approximation() -> None:
    # Table 7b prints "+-28 pp" at p = 0.7, n = 20. That is the normal approximation
    # 1.96 * sqrt(2 * 0.7 * 0.3 / 20) = 0.284; the exact discrete 95th percentile is 30 pp.
    assert aa_band(0.7, 20) == pytest.approx(0.30, abs=1e-12)
    assert round(1.96 * math.sqrt(2 * 0.7 * 0.3 / 20), 2) == 0.28


def test_degenerate_rates_have_zero_band() -> None:
    assert aa_band(1.0, 20) == 0.0
    assert aa_band(0.0, 20) == 0.0


@pytest.mark.parametrize(("p", "n", "q"), [(0.8, 0, 0.95), (1.2, 10, 0.95), (0.8, 10, 1.0)])
def test_rejects_bad_arguments(p: float, n: int, q: float) -> None:
    with pytest.raises(ValueError, match="need"):
        aa_band(p, n, q)
