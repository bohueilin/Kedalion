"""Exercise Gate 1 through raw ticks emitted by the current bimanual recorder."""

import pytest

from kedalion.bringup.gate1_sidecar import gate1_episode, gate1_ticks
from kedalion.gates.verdicts import Gate1Verdict
from tests.unit.bringup.test_gate1_records import FPS, QA, gate1, record_episode, session_records


@pytest.fixture
def current(tmp_path, fake_bimanual, step_clock):
    return record_episode(tmp_path, fake_bimanual, step_clock)


def test_current_producer_healthy_poll_and_idle_ticks_pass(current, tmp_path):
    raw, robot = current
    assert len(raw[1]["packet_error"]) == 12
    assert raw[1]["status_byte"] is raw[1]["telemetry"] is None
    assert len(raw[FPS]["status_byte"]) == 12
    assert {len(values) for values in raw[FPS]["telemetry"].values()} == {12}
    assert gate1(raw, session_records(robot), tmp_path / "gate").verdict is Gate1Verdict.PASS


@pytest.mark.parametrize(
    ("index", "path", "replacement"),
    [
        (FPS, ("status_byte",), None),
        (FPS, ("telemetry",), None),
        (FPS, ("telemetry", "Present_Current"), "remove"),
        (FPS, ("status_byte", "left/wrist_roll"), "remove"),
        (FPS, ("telemetry", "Present_Voltage", "right/wrist_roll"), "remove"),
        (1, ("packet_error",), "remove"),
        (1, ("packet_error", "right/gripper"), "remove"),
        (1, ("packet_error", "right/gripper"), False),
        (1, ("packet_error", "right/gripper"), 256),
        (FPS, ("poll_attempted",), False),
        (1, ("poll_attempted",), True),
        (1, ("poll_cadence_ticks",), "remove"),
        (1, ("poll_cadence_ticks", "status"), 5),
        (1, ("status_byte",), {}),
    ],
)
def test_current_missing_or_contradictory_bus_evidence_is_invalid(
    current, tmp_path, index, path, replacement
):
    raw, robot = current
    target = raw[index]
    for key in path[:-1]:
        target = target[key]
    if replacement == "remove":
        del target[path[-1]]
    else:
        target[path[-1]] = replacement
    out = tmp_path / "gate"
    result = gate1_episode(raw, out, QA, **session_records(robot))
    assert result.verdict is Gate1Verdict.INVALID_EVIDENCE
    assert [f.id for f in result.findings] == ["sidecar.convert"]
    assert not out.exists()


def test_exhausted_poll_and_error_byte_preserve_fault_evidence(current):
    raw, _ = current
    raw[FPS]["status_byte"] = "TimeoutError: no Status reply"
    raw[1]["packet_error"]["left/wrist_roll"] = 2
    ticks = gate1_ticks(raw, FPS, ["wrist_left"])
    assert ticks[FPS].buses["follower_left"].read_failed
    assert ticks[1].buses["follower_left"].packet_error["wrist_roll"] == 2


def test_historical_archive_before_cadence_and_packet_recorder_is_still_readable(current):
    raw, _ = current
    for row in raw:
        row.pop("poll_cadence_ticks")
        row.pop("packet_error")
    ticks = gate1_ticks(raw, FPS, ["wrist_left"])
    assert len(ticks) == len(raw)
    assert ticks[1].buses["follower_left"].packet_error == {}


def test_independent_periods_use_actual_source_tick(tmp_path, fake_bimanual, step_clock):
    raw, _ = record_episode(tmp_path, fake_bimanual, step_clock, ticks=6, periods=(3, 5))
    # Tick three has only Status; tick five has only telemetry. The slice starts at source 3.
    ticks = gate1_ticks(raw[3:6], FPS, ["wrist_left"])
    assert ticks[0].buses["follower_left"].status is not None
    assert ticks[2].buses["follower_left"].status is None
    assert raw[5]["telemetry"] is not None
    raw[5]["telemetry"] = None
    with pytest.raises(ValueError, match="polling cadence"):
        gate1_ticks(raw[3:6], FPS, ["wrist_left"])
