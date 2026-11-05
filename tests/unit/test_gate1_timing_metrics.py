"""Gate 1 timing metrics: nearest-rank percentile, intervals, camera age, duplicates."""

import pytest

from kedalion.gates.qa_metrics import (
    camera_ages,
    duplicate_stats,
    intervals,
    nearest_rank,
)


def test_nearest_rank_vectors():
    hundred = [float(v) for v in range(1, 101)]
    assert nearest_rank(hundred, 0.99) == 99.0
    assert nearest_rank(hundred, 1.0) == 100.0
    assert nearest_rank([float(v) for v in range(1, 11)], 0.99) == 10.0
    assert nearest_rank([float(v) for v in range(1, 1001)], 0.999) == 999.0
    assert nearest_rank([3.0, 1.0, 2.0], 0.5) == 2.0


def test_nearest_rank_rejects_empty_input_and_bad_q():
    with pytest.raises(ValueError, match="at least one"):
        nearest_rank([], 0.5)
    with pytest.raises(ValueError, match="0 < q <= 1"):
        nearest_rank([1.0], 0.0)


def test_intervals_and_camera_ages():
    assert intervals([0.0, 0.5, 1.5]) == [0.5, 1.0]
    assert intervals([0.0]) == []
    assert camera_ages([1.0, 2.0], [0.75, 1.5]) == [0.25, 0.5]
    with pytest.raises(ValueError):
        camera_ages([1.0], [0.5, 0.6])


def test_duplicate_stats_counts_duplicates_and_the_longest_run():
    assert duplicate_stats(["a", "b", "c"]) == (0, 0)
    assert duplicate_stats(["a", "a", "b", "b", "b", "b", "c"]) == (4, 3)
    assert duplicate_stats(["a"]) == (0, 0)
