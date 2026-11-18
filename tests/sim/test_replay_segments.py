"""D-V free-space selection against raw host-clock ticks, on synthetic inputs."""

import json
from itertools import count
from types import SimpleNamespace

import pytest
import yaml

from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from kedalion.sim import replay_segments
from kedalion.sim.model import MOTORS

JOINTS = [f"{arm}_{motor}.pos" for arm in ("left", "right") for motor in MOTORS]
REPLIES = [f"{arm}/{motor}" for arm in ("left", "right") for motor in MOTORS]


def tick(i, **updates):
    positions = dict.fromkeys(JOINTS, float(i))
    start = 100 + i * 50
    return {
        "tick": i,
        "episode_index": 3,
        "phase": "record",
        "q_follower": positions.copy(),
        "a_raw": positions.copy(),
        "a_clamped": positions.copy(),
        "read_error": None,
        "packet_error": dict.fromkeys(REPLIES, 0),
        "status_byte": None,
        "telemetry": None,
        "read_retry_count": {"left": 0, "right": 0},
        "flags": [],
        "clamped": [],
        "t_bus_read_start": start,
        "t_bus_read_end": start + 1,
        "t_send_start": start + 2,
        "t_send_end": start + 3,
    } | updates


def extract(rows, spans=None, minimum=1, mode="TELEOP_RECORD"):
    if spans is None:
        spans = [(rows[0]["tick"], rows[-1]["tick"])]
    return replay_segments.segment_episode(rows, mode, spans, minimum)


def ids(result):
    return [[row["tick"] for row in segment] for segment in result.segments]


def test_gap_exclusions_and_minimum_reconcile_to_rows_without_bridging():
    rows = [tick(i) for i in (0, 1, 2, 3, 4, 5, 8, 9, 10, 11)]
    rows[3]["flags"] = ["SLEW_CLAMP"]
    result = extract(rows, [(1, 10)], minimum=2)
    assert ids(result) == [[1, 2], [4, 5], [8, 9, 10]]
    assert result.segments[0][0] is rows[1]
    assert result.missing_ticks == 2
    assert result.excluded == {"outside_annotation": 2, "clamped": 1}
    result = extract(rows, [(1, 10)], minimum=3)
    assert ids(result) == [[8, 9, 10]]
    assert result.excluded["short_segment"] == 4
    assert sum(result.excluded.values()) + sum(map(len, result.segments)) == len(rows)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"flags": ["HOLD_ENABLE_RELEASED"]}, "hold"),
        ({"flags": ["NO_ACTION"], "a_raw": {}}, "hold"),
        ({"flags": ["PARK"]}, "park"),
        ({"flags": ["COMMISSIONING_FK"]}, "commissioning"),
        ({"flags": ["PINCH_RELEASE"]}, "contact"),
        ({"flags": ["CAGE_SLOW"]}, "clamped"),
        ({"packet_error": dict.fromkeys(REPLIES, 4)}, "bus_error"),
        ({"packet_error": {}}, "incomplete_replies"),
        ({"packet_error": {REPLIES[0]: 0}}, "incomplete_replies"),
        ({"status_byte": dict.fromkeys(REPLIES, 1)}, "bus_error"),
        ({"status_byte": "TimeoutError: poll timed out"}, "bus_error"),
        ({"telemetry": {"Present_Current": "ConnectionError"}}, "bus_error"),
        (
            {"a_raw": {}, "a_clamped": {}, "t_send_start": None, "t_send_end": None},
            "no_send",
        ),
        (
            {
                "a_raw": {},
                "a_clamped": {},
                "q_follower": None,
                "flags": ["READ_FAIL"],
                "read_error": "TimeoutError: no fresh observation",
                "t_send_start": None,
                "t_send_end": None,
                "packet_error": {},
            },
            "failed_read",
        ),
    ],
)
def test_ineligible_observed_tick_separates_two_segments(change, reason):
    result = extract([tick(0), tick(1, **change), tick(2)])
    assert ids(result) == [[0], [2]]
    assert result.excluded == {reason: 1}


def test_nonempty_actual_clamp_list_excludes_even_without_flag():
    middle = tick(1)
    middle["a_raw"][JOINTS[0]] += 1.0
    middle["clamped"] = [JOINTS[0]]
    result = extract([tick(0), middle, tick(2)])
    assert ids(result) == [[0], [2]]
    assert result.excluded == {"clamped": 1}


def test_recovered_read_retry_and_log_only_tracking_do_not_condition_the_sample():
    row = tick(1, flags=["TRACKING_ERROR"], read_retry_count={"left": 1, "right": 0})
    assert ids(extract([tick(0), row, tick(2)])) == [[0, 1, 2]]


@pytest.mark.parametrize(
    "change",
    [
        {"tick": True},
        {"tick": 0},
        {"episode_index": 4},
        {"phase": "reset"},
        {"flags": "SLEW_CLAMP"},
        {"clamped": None},
        {"q_follower": {JOINTS[0]: 0}},
        {"a_clamped": dict.fromkeys(JOINTS, False)},
        {"a_clamped": dict.fromkeys(JOINTS, float("nan"))},
        {"a_raw": {JOINTS[0]: 1}},
        {"read_error": False},
        {"packet_error": dict.fromkeys(REPLIES, -1)},
        {"status_byte": {"left/gripper": True}},
        {"telemetry": []},
        {"t_send_start": None},
        {"t_send_end": None},
        {"t_bus_read_end": 1},
        {"t_bus_read_start": 101},
        {"t_send_start": 130},
        {"t_send_end": 153.0},
        {"t_send_start": None, "t_send_end": None},
        {"clamped": [JOINTS[0]]},
    ],
)
def test_refuses_corrupt_rows_including_those_outside_annotations(change):
    with pytest.raises(ValueError):
        extract([tick(0), tick(1, **change), tick(2)], [(2, 2)])


@pytest.mark.parametrize(
    "spans",
    [[(0, 1), (1, 2)], [(2, 1)], [(0, 3)], [(True, 1)], [[0]], [(2, 2), (0, 0)]],
)
def test_annotation_intervals_must_be_ordered_and_refer_to_real_endpoints(spans):
    with pytest.raises(ValueError):
        extract([tick(0), tick(1), tick(2)], spans)


def test_empty_annotations_preserve_the_entire_denominator():
    result = extract([tick(0), tick(1)], [])
    assert result.segments == []
    assert result.excluded == {"outside_annotation": 2}


def test_phase_selects_record_or_rollout_and_refuses_mixed_episodes():
    assert ids(extract([tick(0)], mode="SHADOW")) == [[0]]
    assert ids(extract([tick(0, phase="rollout")], mode="AUTONOMOUS_SUPERVISED")) == [[0]]
    with pytest.raises(ValueError):
        extract([tick(0)], mode="AUTONOMOUS_SUPERVISED")
    with pytest.raises(ValueError):
        extract([tick(0)], mode="unrecognized")


def test_extracts_rows_written_by_the_sidecar_with_synthetic_reply_packets(tmp_path, repo_root):
    class Bus:
        def __init__(self):
            self.motors = {name: SimpleNamespace(id=i) for i, name in enumerate(MOTORS, 1)}
            self.packet_handler = SimpleNamespace(readRx=lambda *_: ([0], 0, 0))

        def sync_read(self, register, **kwargs):
            for motor in self.motors.values():
                self.packet_handler.readRx(None, motor.id, 1)
            return dict.fromkeys(self.motors, 0)

    class Follower:
        def __init__(self):
            self.left_arm = SimpleNamespace(bus=Bus())
            self.right_arm = SimpleNamespace(bus=Bus())

        def get_observation(self):
            self.left_arm.bus.sync_read("Present_Position")
            self.right_arm.bus.sync_read("Present_Position")
            return dict.fromkeys(JOINTS, 0.0)

        def send_action(self, action):
            return dict(action)

    cfg = yaml.safe_load((repo_root / "configs/data/sidecar.yaml").read_bytes())
    recorder = SidecarRobot(
        Follower(),
        cfg["status_every_ticks"],
        cfg["telemetry_every_ticks"],
        cfg["telemetry_registers"],
        clock=count(100).__next__,
    )
    path = tmp_path / "episode.jsonl"
    recorder.open_sidecar(path, "record", 7)
    for _ in range(3):
        q = recorder.get_observation()
        recorder.send_action(q)
    recorder.close_sidecar()
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert rows[1]["packet_error"] == dict.fromkeys(REPLIES, 0)
    assert ids(extract(rows)) == [[0, 1, 2]]


@pytest.mark.parametrize("state", ["HOLD", "PARKING", "TRANSITION", "SHADOW_PRINTED_AS_TELEOP"])
def test_bound_transition_state_overrides_clean_looking_flags(state):
    rows = [tick(0, replay_state="TELEOP_RECORD"), tick(1, replay_state=state), tick(2)]
    assert ids(extract(rows)) == [[0], [2]]


def test_no_missing_interval_endpoint_and_nonpositive_minimum():
    with pytest.raises(ValueError):
        extract([tick(0), tick(2)], [(1, 2)])
    with pytest.raises(ValueError):
        extract([tick(0), tick(1)], minimum=0)
    with pytest.raises(ValueError):
        extract([], [])


def test_partial_telemetry_reply_cannot_enter_a_free_space_segment():
    incomplete = tick(1, telemetry={"Present_Current": {"left/gripper": 0}})
    result = extract([tick(0), incomplete, tick(2)])
    assert ids(result) == [[0], [2]]
    assert result.excluded == {"incomplete_replies": 1}


def test_suppressed_tick_cannot_carry_raw_action_provenance():
    row = tick(1, a_clamped={}, t_send_start=None, t_send_end=None)
    with pytest.raises(ValueError, match="suppressed"):
        extract([tick(0), row])


def test_raw_annotation_must_be_a_sequence():
    with pytest.raises(ValueError, match="annotation"):
        replay_segments.segment_episode([tick(0)], "TELEOP_RECORD", None, 1)


def test_leaving_and_reentering_recording_between_reads_restarts_model_state():
    rows = [tick(i, replay_state="TELEOP_RECORD") for i in range(4)]
    rows[2]["replay_restart"] = True
    result = extract(rows)
    assert ids(result) == [[0, 1], [2, 3]]
    assert result.excluded == {}
    assert result.missing_ticks == 0


def test_restart_marker_requires_a_boolean():
    with pytest.raises(ValueError, match="replay_restart"):
        extract([tick(0, replay_restart="false")])


@pytest.mark.parametrize(
    "partial",
    [
        {"telemetry": {}},
        {"telemetry": {"Present_Temperature": dict.fromkeys(REPLIES, 31)}},
        {"telemetry": None, "status_byte": None, "poll_attempted": True},
        {"telemetry": None, "status_byte": dict.fromkeys(REPLIES, 0), "poll_attempted": False},
    ],
)
def test_nonempty_poll_requires_a_complete_batch_and_consistent_attempt_marker(partial):
    result = extract([tick(0), tick(1, **partial), tick(2)])
    assert ids(result) == [[0], [2]]
    assert result.excluded == {"incomplete_replies": 1}


@pytest.mark.parametrize("attempted", [True, None])
def test_status_only_poll_still_eligible_with_or_without_legacy_attempt_marker(attempted):
    row = tick(1, status_byte=dict.fromkeys(REPLIES, 0))
    if attempted is not None:
        row["poll_attempted"] = attempted
    assert ids(extract([tick(0), row, tick(2)])) == [[0, 1, 2]]
