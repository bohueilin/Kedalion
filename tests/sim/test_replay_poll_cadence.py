"""Distinguish missing scheduled registers from intentionally independent poll cadences."""

import json
from itertools import count
from types import SimpleNamespace

import pytest

from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from kedalion.sim.replay_segments import TELEMETRY, segment_episode
from tests.sim.test_replay_segments import REPLIES, tick


def batch():
    return {name: dict.fromkeys(REPLIES, 0) for name in TELEMETRY}


def row(index, status_period=30, telemetry_period=30, **changes):
    status = index % status_period == 0
    telemetry = index % telemetry_period == 0
    return (
        tick(
            index,
            poll_cadence_ticks={"status": status_period, "telemetry": telemetry_period},
            poll_attempted=status or telemetry,
            status_byte=dict.fromkeys(REPLIES, 0) if status else None,
            telemetry=batch() if telemetry else None,
        )
        | changes
    )


def score(rows):
    return segment_episode(rows, "TELEOP_RECORD", [(rows[0]["tick"], rows[-1]["tick"])], 1)


@pytest.mark.parametrize("missing", ["status_byte", "telemetry", "both", "poll_attempted"])
def test_either_entire_component_is_required_on_an_expected_poll(missing):
    rows = [row(29), row(30), row(31)]
    if missing == "both":
        rows[1].update(status_byte=None, telemetry=None, poll_attempted=False)
    else:
        rows[1][missing] = None
    result = score(rows)
    assert [[r["tick"] for r in group] for group in result.segments] == [[29], [31]]
    assert result.excluded == {"incomplete_replies": 1}


@pytest.mark.parametrize("periods", [(30, 30), (1, 30), (30, 1), (2, 3)])
def test_eligible_nonpoll_and_intentional_independent_reads(periods):
    rows = [row(i, *periods) for i in range(37)]
    assert [len(group) for group in score(rows).segments] == [37]


@pytest.mark.parametrize(
    "change",
    ["drop_from_one", "different", "zero_period", "boolean_period", "unknown_key", "null_cadence"],
)
def test_rejects_inconsistent_recorded_cadence(change):
    rows = [row(0), row(1)]
    if change == "drop_from_one":
        del rows[1]["poll_cadence_ticks"]
    elif change == "different":
        rows[1]["poll_cadence_ticks"]["status"] = 1
    elif change in {"zero_period", "boolean_period"}:
        rows[1]["poll_cadence_ticks"]["status"] = 0 if change == "zero_period" else True
    elif change == "null_cadence":
        rows[1]["poll_cadence_ticks"] = None
    else:
        rows[1]["poll_cadence_ticks"]["unknown"] = 1
    with pytest.raises(ValueError):
        score(rows)


@pytest.mark.parametrize("missing", ["status_byte", "telemetry"])
def test_even_unstamped_legacy_tick_zero_cannot_have_only_half_the_first_poll(missing):
    item = row(0)
    del item["poll_cadence_ticks"], item["poll_attempted"]
    item[missing] = None
    assert score([item]).excluded == {"incomplete_replies": 1}


def test_sidecar_records_the_actual_constructor_periods_with_each_observation(tmp_path):
    fake = SimpleNamespace(get_observation=lambda: {}, send_action=lambda a: a)
    robot = SidecarRobot(fake, 2, 3, [], clock=count(100).__next__)
    path = tmp_path / "sidecar.jsonl"
    robot.open_sidecar(path, "record", 0)
    for _ in range(7):
        robot.get_observation()
        robot.send_action({})
    robot.close_sidecar()
    rows = [json.loads(x) for x in path.read_bytes().splitlines()]
    assert [r["poll_cadence_ticks"] for r in rows] == [{"status": 2, "telemetry": 3}] * 7
    assert [r["tick"] for r in rows if r["status_byte"] is not None] == [0, 2, 4, 6]
    assert [r["tick"] for r in rows if r["telemetry"] is not None] == [0, 3, 6]
