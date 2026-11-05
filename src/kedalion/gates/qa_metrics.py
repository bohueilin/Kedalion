"""Pure metric functions for Gate 1 (episode QA, appendix Table 6); no I/O, no limits.

Percentiles use the nearest-rank method (the ceil(q * n)-th smallest value), named
here so the stdlib verifier can re-derive every number from the stored sidecar bytes.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Sequence


def nearest_rank(values: Sequence[float], q: float) -> float:
    """Nearest-rank percentile: the ceil(q * n)-th smallest value, for 0 < q <= 1."""
    if not values:
        raise ValueError("nearest_rank needs at least one value")
    if not 0.0 < q <= 1.0:
        raise ValueError("q must satisfy 0 < q <= 1")
    ordered = sorted(values)
    rank = max(1, math.ceil(round(q * len(ordered), 9)))
    return ordered[rank - 1]


def intervals(stamps: Sequence[float]) -> list[float]:
    """Differences between consecutive stamps (loop periods, frame arrival gaps)."""
    return [later - earlier for earlier, later in itertools.pairwise(stamps)]


def camera_ages(t_loop_s: Sequence[float], t_frame_s: Sequence[float]) -> list[float]:
    """Age of the newest frame at each tick: t_loop_start minus its arrival stamp."""
    return [loop - frame for loop, frame in zip(t_loop_s, t_frame_s, strict=True)]


def duplicate_stats(frame_hashes: Sequence[str]) -> tuple[int, int]:
    """(duplicates, longest run): a duplicate is a tick whose frame hash equals the
    previous tick's; a run is a maximal stretch of consecutive duplicates."""
    duplicates = run = longest = 0
    for previous, current in itertools.pairwise(frame_hashes):
        if current == previous:
            duplicates += 1
            run += 1
            longest = max(longest, run)
        else:
            run = 0
    return duplicates, longest
