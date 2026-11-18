"""The Table 7d percentile labels specify exact decimal ranks at finite sample sizes."""

import math
from dataclasses import asdict
from fractions import Fraction

import pytest

from kedalion.bringup import latency_components as view
from kedalion.bringup.timing import percentile, summarize
from kedalion.gates.qa_metrics import nearest_rank


@pytest.mark.parametrize(
    "n,q", [(1000, 99.9), (10000, 99.9), (100, 7.0), (100, 7.0000000001), (101, 99.9)]
)
def test_timing_and_qa_use_the_same_mathematically_defined_order_statistic(n, q):
    samples = list(range(n, 0, -1))
    expected = math.ceil(Fraction(str(q)) * n / 100)
    assert percentile(samples, q) == expected
    assert nearest_rank(samples, float(Fraction(str(q)) / 100)) == expected


def test_one_slow_observation_is_the_maximum_and_not_the_1000_call_p999():
    summary = summarize([2.0] * 999 + [71.0])
    assert (summary.p999, summary.max) == (2.0, 71.0)


def test_reader_identifies_reproducible_historical_tail_and_refuses_arbitrary_edit():
    values = list(range(1, 1001))
    historical = {"n": 1000, "p50": 500, "p99": 990, "p999": 1000, "max": 1000}
    observed = view.forward_summary_method(values, historical, None)
    assert observed == "historical-float-nearest-rank"
    with pytest.raises(ValueError):
        view.forward_summary_method(values, historical | {"p999": 998}, None)
    with pytest.raises(ValueError):
        view.forward_summary_method(values, historical, "exact-decimal-nearest-rank")
    assert (
        view.forward_summary_method(values, asdict(summarize(values)), "exact-decimal-nearest-rank")
        == "exact-decimal-nearest-rank"
    )
