"""Interval and test statistics for Gate 2 (appendix Table 7b). Standard library only.

Every function is exact or closed-form; the Table 7b rows are the test vectors.
"""

from __future__ import annotations

import math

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
