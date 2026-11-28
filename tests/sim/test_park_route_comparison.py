"""Hypothetical model goals for comparing F-04 command timing without actuation."""

import numpy as np
import pytest


def setup():
    start = {"left_pan": 0.0, "left_lift": 0.0, "right_pan": 0.0, "right_lift": 0.0}
    end = {"left_pan": 4.0, "left_lift": 1.0, "right_pan": 2.0, "right_lift": 0.0}
    return start, end, dict.fromkeys(start, 1.0)


def test_all_routes_keep_caps_and_the_same_endpoints_and_expose_arrival_order():
    from kedalion.sim.park_route_comparison import MODES, route

    a, b, c = setup()
    expected = {
        "stock": [1, 1, 1],
        "synchronous": [1, 0.25, 0.5],
        "each_arm": [1, 0.25, 1],
        "left_first": [1, 0.25, 0],
        "right_first": [0, 0, 1],
    }
    for mode in MODES:
        result = route(a, b, c, mode, timeout=12)
        goals = result["goals"]
        assert goals[0] == a and goals[-1] == b
        assert [goals[1][k] for k in ("left_pan", "left_lift", "right_pan")] == expected[mode]
        assert (
            len(goals) - 1
            == result["arrival_tick"]
            == (6 if mode in ("left_first", "right_first") else 4)
        )
        for before, after in zip(goals[:-1], goals[1:], strict=True):
            assert all(abs(after[k] - before[k]) <= c[k] for k in b)
        assert result["planned_arrival_tick"] == result["arrival_tick"]


def test_timeout_suppresses_the_write_and_stationary_arm_adds_no_delay():
    from kedalion.sim.park_route_comparison import MODES, route

    a, b, c = setup()
    for mode in MODES:
        empty = route(b, b, c, mode, timeout=1)
        assert empty["goals"] == [b] and empty["arrival_tick"] == 0
        only = a | {"right_pan": 2.0}
        assert route(a, only, c, mode, timeout=3)["goals"] == [a, a | {"right_pan": 1.0}, only]
    missed = route(a, b, c, "right_first", timeout=6)
    assert missed["arrival_tick"] is None and missed["planned_arrival_tick"] == 6
    assert len(missed["goals"]) == 6 and missed["goals"][-1] != b


def test_quarter_samples_find_crossing_missed_at_the_command_boundaries():
    from kedalion.sim.park_route_comparison import quarter_samples, route

    a, b, c = setup()
    samples = list(quarter_samples(route(a, b, c, "synchronous", 12)["goals"]))
    assert len(samples) == 17 and samples[0] == (0, a) and samples[-1] == (16, b)
    holds = [i for i, pose in samples if 1.1 < pose["left_pan"] < 1.4]
    assert holds == [5]
    assert not any(i % 4 == 0 for i in holds)

    def fence(pose):
        return pose["right_pan"] > 1 and pose["left_pan"] == 0

    assert any(fence(p) for _, p in quarter_samples(route(a, b, c, "right_first", 12)["goals"]))
    assert not any(fence(p) for _, p in quarter_samples(route(a, b, c, "left_first", 12)["goals"]))


@pytest.mark.parametrize(
    ("mutation", "mode", "timeout"),
    [
        ("key", "stock", 5),
        ("nan", "synchronous", 5),
        ("zero", "each_arm", 5),
        ("bad-arm", "left_first", 5),
        ("none", "other", 5),
        ("none", "stock", True),
    ],
)
def test_invalid_route_sources_cannot_yield_a_comparison(mutation, mode, timeout):
    from kedalion.sim.park_route_comparison import route

    a, b, c = setup()
    if mutation == "key":
        del c["left_pan"]
    if mutation == "nan":
        a["right_pan"] = np.nan
    if mutation == "zero":
        c["right_lift"] = 0
    if mutation == "bad-arm":
        for m in (a, b, c):
            m["extra"] = m.pop("right_lift")
    with pytest.raises(ValueError):
        route(a, b, c, mode, timeout)


def test_population_checks_the_original_caps_mapping_dispositions_and_draws():
    from copy import deepcopy

    from kedalion.sim.park_route_comparison import validate_population

    caps = {"left_pan": 1.0}
    digests = {"configs/sim/joint_mapping.yaml": "source-map"}
    rows = [
        {"draw": 0, "start_response": "HOLD", "outcome": "START_HOLD"},
        {"draw": 1, "start_response": "OK", "outcome": "CLEAR_AT_SAMPLED_GOALS"},
        {"draw": 2, "start_response": "SLOW", "outcome": "CROSSED_HOLD"},
    ]
    source = {
        "setup": {"caps": caps},
        "config_sha256": digests,
        "runs": rows,
        "counts": {
            "draws": 3,
            "eligible_starts": 2,
            "excluded_start_hold": 1,
            "completed_with_interior_hold": 1,
            "completed_without_interior_hold": 1,
            "timed_out": 0,
        },
    }
    assert validate_population(source, caps, digests) == [1, 2]
    for change in ("cap", "map", "disposition", "missing", "duplicate", "count"):
        altered = deepcopy(source)
        if change == "cap":
            altered["setup"]["caps"]["left_pan"] = 2.0
        elif change == "map":
            altered["config_sha256"]["configs/sim/joint_mapping.yaml"] = "other-map"
        elif change == "disposition":
            altered["runs"][0]["outcome"] = "CROSSED_HOLD"
        elif change == "missing":
            altered["runs"].pop()
        elif change == "duplicate":
            altered["runs"][1]["draw"] = 2
        else:
            altered["counts"]["completed_with_interior_hold"] = 0
        with pytest.raises(ValueError):
            validate_population(altered, caps, digests)
