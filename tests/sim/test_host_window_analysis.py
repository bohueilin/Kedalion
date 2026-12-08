import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("timing", ROOT / "tools/analyze_host_windows.py")
timing = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(timing)


def test_mixed_idle_window_never_bridges_a_reset_or_missing_sample():
    samples = [
        dict(ns=t * 10**9, user_idle_level=level, seconds_since_input=idle)
        for t, level, idle in [
            (0, 128, 301),
            (1, 128, 302),
            (2, 0, 0),
            (3, 128, 307),
            (6, 128, 310),
            (7, 128, 311),
            (8, 128, 305),
        ]
    ]
    beats = list(range(0, 8 * 10**9, 500_000_000))
    result = timing.exposure(samples, "natural", beats, 0, 8 * 10**9)
    assert result["sampled_qualified_s"] == 2
    assert result["longest_sampled_block_s"] == 1
    assert result["qualified_gap_ns"]["n"] == 4


def test_distributions_use_observed_nearest_rank_and_reject_empty():
    assert timing.distribution([90, 20, 10]) == dict(p50=20, p95=90, p99=90, maximum=90, n=3)
    with pytest.raises(ValueError):
        timing.distribution([])
