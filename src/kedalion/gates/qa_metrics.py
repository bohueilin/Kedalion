"""Pure metric functions for Gate 1 (episode QA, appendix Table 6); no I/O, no limits.

Percentiles use the nearest-rank method (the ceil(q * n)-th smallest value), named
here so the stdlib verifier can re-derive every number from the stored sidecar bytes.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterable, Mapping, Sequence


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


#: One encoder revolution in LeRobot degrees: 4096 steps per revolution (appendix
#: Table 1.11) at 360/4095 degrees per step (LeRobot DEGREES, appendix Table 1.25).
WRAP_PERIOD_DEG = 360.0 * 4096 / 4095


def unwrap_deg(series: Sequence[float], period_deg: float = WRAP_PERIOD_DEG) -> list[float]:
    """Remove encoder-seam jumps: shift each step by whole periods into +-P/2."""
    if not series:
        return []
    unwrapped = [series[0]]
    offset = 0.0
    for previous, current in itertools.pairwise(series):
        offset -= period_deg * round((current - previous) / period_deg)
        unwrapped.append(current + offset)
    return unwrapped


def step_magnitudes(series: Sequence[float]) -> list[float]:
    """Absolute per-tick change of one joint channel."""
    return [abs(later - earlier) for earlier, later in itertools.pairwise(series)]


def velocity_spikes(q_deg: Sequence[float], t_s: Sequence[float], limit_deg_s: float) -> list[int]:
    """Tick indices i >= 1 with abs(q[i] - q[i-1]) > limit_deg_s * (t[i] - t[i-1])."""
    if len(q_deg) != len(t_s):
        raise ValueError("q_deg and t_s differ in length")
    return [
        i
        for i in range(1, len(q_deg))
        if abs(q_deg[i] - q_deg[i - 1]) > limit_deg_s * (t_s[i] - t_s[i - 1])
    ]


def _moving(q_by_joint: Mapping[str, Sequence[float]], i: int, speed: float) -> bool:
    return any(abs(series[i] - series[i - 1]) >= speed for series in q_by_joint.values())


def idle_trim_start(
    q_by_joint: Mapping[str, Sequence[float]],
    t_s: Sequence[float],
    speed_deg_per_frame: float,
    min_idle_s: float,
) -> int:
    """First tick to keep. When every joint stays below speed_deg_per_frame per tick for
    longer than min_idle_s at the start, keep from the last still tick; otherwise 0."""
    n = len(t_s)
    first_moving = next((i for i in range(1, n) if _moving(q_by_joint, i, speed_deg_per_frame)), n)
    idle_end = first_moving - 1
    return idle_end if t_s[idle_end] - t_s[0] > min_idle_s else 0


def end_hold_s(
    q_by_joint: Mapping[str, Sequence[float]],
    t_s: Sequence[float],
    speed_deg_per_frame: float,
) -> float:
    """Length of the trailing segment in which every joint stays below the speed."""
    last_moving = next(
        (i for i in range(len(t_s) - 1, 0, -1) if _moving(q_by_joint, i, speed_deg_per_frame)),
        0,
    )
    return t_s[-1] - t_s[last_moving]


def pooled_p999(step_lists: Iterable[Sequence[float]]) -> float:
    """Nearest-rank p99.9 (Table 6 leader spikes) of steps pooled over episodes."""
    pooled = [step for steps in step_lists for step in steps]
    return nearest_rank(pooled, 0.999)


def joint_matches(name: str, suffixes: Iterable[str]) -> bool:
    """True when a joint key equals a suffix or ends with "_<suffix>"."""
    return any(name == suffix or name.endswith("_" + suffix) for suffix in suffixes)
