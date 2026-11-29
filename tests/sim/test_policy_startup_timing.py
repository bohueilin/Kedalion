"""Separate the first payload's round trip from the policy's own child-process computation."""

import pytest

from kedalion.sim.policy_startup_timing import request_phases


def test_request_phases_use_observed_parent_and_child_stamps():
    assert request_phases(100, 1100, 1150, 1500) == {
        "before_child_ns": 1000,
        "child_compute_ns": 50,
        "after_child_ns": 350,
        "round_trip_ns": 1400,
    }
    assert request_phases(1, 1, 1, 1)["round_trip_ns"] == 0


@pytest.mark.parametrize(
    "stamps",
    [(5, 4, 6, 7), (1, 5, 4, 7), (1, 5, 7, 6), (None, 5, 7, 8), (True, 5, 7, 8), (-1, 5, 7, 8)],
)
def test_incomplete_or_inverted_clocks_refuse(stamps):
    with pytest.raises(ValueError, match="stamps"):
        request_phases(*stamps)
