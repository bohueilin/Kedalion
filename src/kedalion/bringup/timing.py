"""Timing statistics for Week-0 benchmarks; percentiles use the nearest-rank method."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise

from kedalion.stats import percentile_nearest_rank

NS_PER_MS = 1_000_000

# Appendix Tables 4c and 7d, checkpoint forward timing in the offline benchmark.
ACT_FORWARD_SCOPE = {
    "policy": "ACT",
    "device": "mps",
    "dtype": "fp32",
    "batch_size": 1,
    "input": "dataset observations",
    "cameras": "idle",
    "encoder": "idle",
    "timing_window": "predict_action_chunk only, MPS synchronized before and after",
}


def percentile(values: Sequence[float], q: float) -> float:
    """Nearest-rank percentile: the smallest sample with at least q % of samples <= it."""
    if not values:
        raise ValueError("no samples")
    if not 0 < q <= 100:
        raise ValueError("q must be in (0, 100]")
    return percentile_nearest_rank(values, Fraction(str(q)) / 100)


@dataclass(frozen=True)
class Summary:
    n: int
    p50: float
    p99: float
    p999: float
    max: float


def summarize(values: Sequence[float]) -> Summary:
    return Summary(
        n=len(values),
        p50=percentile(values, 50),
        p99=percentile(values, 99),
        p999=percentile(values, 99.9),
        max=max(values),
    )


@dataclass(frozen=True)
class LoopReport:
    n_ticks: int
    period_ms: Summary
    lateness_ms: Summary
    overrun_fraction: float
    camera_age_ms: dict[str, Summary]


def loop_report(ticks: Sequence[dict], period_ns: int, cameras: Sequence[str]) -> LoopReport:
    """Ticks carry t_scheduled, t_loop_start, t_work_end and t_cam_<name> (perf_counter_ns).

    A tick overruns when its work ends after the next scheduled slot; camera age is
    t_loop_start - t_cam_<name> (Table 6); ticks without a frame stamp are skipped for age.
    """
    if len(ticks) < 2:
        raise ValueError("need at least two ticks")
    starts = [tick["t_loop_start"] for tick in ticks]
    periods = [(b - a) / NS_PER_MS for a, b in pairwise(starts)]
    lateness = [(tick["t_loop_start"] - tick["t_scheduled"]) / NS_PER_MS for tick in ticks]
    overruns = sum(tick["t_work_end"] > tick["t_scheduled"] + period_ns for tick in ticks)
    ages = {}
    for name in cameras:
        values = [
            (tick["t_loop_start"] - tick[f"t_cam_{name}"]) / NS_PER_MS
            for tick in ticks
            if tick.get(f"t_cam_{name}") is not None
        ]
        ages[name] = summarize(values)
    return LoopReport(
        n_ticks=len(ticks),
        period_ms=summarize(periods),
        lateness_ms=summarize(lateness),
        overrun_fraction=overruns / len(ticks),
        camera_age_ms=ages,
    )
