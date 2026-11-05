"""Nearest-rank percentile, the named latency method (Table 7d)."""

import pytest

from kedalion.stats import percentile_nearest_rank

ONE_TO_HUNDRED = [float(v) for v in range(100, 0, -1)]  # deliberately unsorted


@pytest.mark.parametrize(("q", "expected"), [(0.5, 50.0), (0.99, 99.0), (1.0, 100.0), (0.07, 7.0)])
def test_nearest_rank_on_one_to_hundred(q: float, expected: float) -> None:
    assert percentile_nearest_rank(ONE_TO_HUNDRED, q) == expected


def test_single_value() -> None:
    assert percentile_nearest_rank([4.2], 0.99) == 4.2


def test_rejects_empty_input() -> None:
    with pytest.raises(ValueError, match="at least one value"):
        percentile_nearest_rank([], 0.5)


@pytest.mark.parametrize("q", [0.0, 1.5])
def test_rejects_bad_quantile(q: float) -> None:
    with pytest.raises(ValueError, match="0 < q <= 1"):
        percentile_nearest_rank([1.0], q)
