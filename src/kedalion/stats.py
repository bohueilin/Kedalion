"""Interval and test statistics for Gate 2 (appendix Table 7b). Standard library only.

Every function is exact or closed-form; the Table 7b rows are the test vectors.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from fractions import Fraction

#: Two-sided 95 % standard-normal quantile (appendix Table 7b states z = 1.959964).
Z95 = 1.959963984540054


def _check_counts(k: int, n: int) -> None:
    if n <= 0 or not 0 <= k <= n:
        raise ValueError(f"need n > 0 and 0 <= k <= n, got k={k}, n={n}")


def wilson_interval(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Two-sided Wilson score interval for k successes in n trials (Table 7b formula)."""
    _check_counts(k, n)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1.0 - p) / n + z * z / (4 * n * n))
    # At k = 0 and k = n the endpoints are exactly 0 and 1 algebraically; avoid float residue.
    low = 0.0 if k == 0 else max(0.0, center - half)
    high = 1.0 if k == n else min(1.0, center + half)
    return low, high


_BISECTION_STEPS = 200  # halves [0, 1] far below double-precision resolution


def _binom_pmf(i: int, n: int, p: float) -> float:
    return math.comb(n, i) * p**i * (1.0 - p) ** (n - i)


def _binom_cdf(k: int, n: int, p: float) -> float:
    return sum(_binom_pmf(i, n, p) for i in range(k + 1))


def _bisect(f: Callable[[float], float]) -> float:
    """Root on [0, 1] of a monotone f whose values at 0 and 1 have opposite signs."""
    lo, hi = 0.0, 1.0
    f_lo = f(lo)
    for _ in range(_BISECTION_STEPS):
        mid = (lo + hi) / 2
        f_mid = f(mid)
        if (f_mid > 0) == (f_lo > 0):
            lo, f_lo = mid, f_mid
        else:
            hi = mid
    return (lo + hi) / 2


def clopper_pearson(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Exact (Clopper-Pearson) two-sided interval with alpha / 2 in each tail (Table 7b).

    A one-sided 95 % lower confidence bound is clopper_pearson(k, n, alpha=0.10)[0].
    """
    _check_counts(k, n)
    if not 0.0 < alpha < 1.0:
        raise ValueError(f"need 0 < alpha < 1, got {alpha}")
    tail = alpha / 2
    lower = 0.0 if k == 0 else _bisect(lambda p: (1.0 - _binom_cdf(k - 1, n, p)) - tail)
    upper = 1.0 if k == n else _bisect(lambda p: _binom_cdf(k, n, p) - tail)
    return lower, upper


def mcnemar_exact_p(b: int, c: int) -> float:
    """Exact two-sided McNemar p-value for b and c discordant pairs (Table 7b paired design).

    p = min(1, 2 * P(X <= min(b, c))) with X ~ Binomial(b + c, 1/2); exact integer arithmetic.
    """
    if b < 0 or c < 0:
        raise ValueError(f"discordant counts must be >= 0, got b={b}, c={c}")
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(b, c) + 1))
    return min(1.0, 2 * tail / 2**n)


_CUMULATIVE_TOLERANCE = 1e-12  # float accumulation slack; no Table 7b vector lies within 0.002 of q


def aa_band(p: float, n: int, q: float = 0.95) -> float:
    """q-quantile of |k1/n - k2/n| for independent k1, k2 ~ Binomial(n, p) (A/A null, Table 7b).

    Returns the smallest d = j / n with P(|k1 - k2| <= j) >= q (exact discrete quantile, not the
    normal approximation).
    """
    if n <= 0:
        raise ValueError(f"need n > 0, got {n}")
    if not 0.0 <= p <= 1.0:
        raise ValueError(f"need 0 <= p <= 1, got {p}")
    if not 0.0 < q < 1.0:
        raise ValueError(f"need 0 < q < 1, got {q}")
    pmf = [_binom_pmf(i, n, p) for i in range(n + 1)]
    mass = [0.0] * (n + 1)
    for i, p_i in enumerate(pmf):
        for j, p_j in enumerate(pmf):
            mass[abs(i - j)] += p_i * p_j
    cumulative = 0.0
    for gap, gap_mass in enumerate(mass):
        cumulative += gap_mass
        if cumulative >= q - _CUMULATIVE_TOLERANCE:
            return gap / n
    return 1.0


def percentile_nearest_rank(values: Sequence[float], q: float) -> float:
    """Nearest-rank percentile: the ceil(q * n)-th smallest value, 1-based.

    This is the named percentile method for the latency items of Table 7d. q is read as an
    exact decimal through str(q), so q = 0.07 over 100 values is rank 7, not 8.
    """
    if not values:
        raise ValueError("need at least one value")
    if not 0.0 < q <= 1.0:
        raise ValueError(f"need 0 < q <= 1, got {q}")
    ordered = sorted(values)
    rank = math.ceil(Fraction(str(q)) * len(ordered))
    return ordered[rank - 1]
