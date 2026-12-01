"""Bind a guarded timeout's two durable operations to the production queue selection."""

import json

import pytest

from kedalion.evidence.hold_resend import FOLLOWUP, JOINTS, observation_rows
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from tests.unit.bringup.test_policy_feed import session


@pytest.fixture
def timeout_slot(tmp_path, fake_bimanual, policy_fakes, step_clock):
    fake_bimanual.action_features = dict.fromkeys(JOINTS, float)
    fake_bimanual.positions = dict.fromkeys(JOINTS, 0.0)
    side = SidecarRobot(fake_bimanual, 30, 30, ["Present_Temperature"], clock=step_clock)
    path = tmp_path / "rollout_000002.jsonl"
    side.open_sidecar(path, "rollout", 2)
    robot, _, link, feed = session(tmp_path, side, policy_fakes)
    side._clock = link.clock
    chunk = [dict.fromkeys(JOINTS, tick * 0.1) for tick in range(25)]
    feed.step(robot, probe=chunk)
    link.clock.tick()
    feed.step(robot)
    link.clock.tick()
    fake_bimanual.obs_error = TimeoutError("fixture camera timeout")
    step = feed.step(robot)
    side.close_sidecar()
    return path, feed, step, fake_bimanual.sent


def test_timeout_hold_evidence_preserves_the_selected_proposal_and_actual_resend(timeout_slot):
    path, _, _, sent = timeout_slot
    original = [json.loads(line) for line in path.read_bytes().splitlines()]
    assert [row.get("tick") for row in original] == [0, 1, 2, None]
    failed, write = original[-2:]
    assert failed["t_send_end"] is None and failed["flags"] == ["READ_FAIL"]
    assert failed["read_error"].startswith("TimeoutError:") and failed["q_follower"] is None
    assert write["a_raw"] == dict.fromkeys(JOINTS, 0.2)
    assert write["a_clamped"] == sent[-1] == sent[-2] == dict.fromkeys(JOINTS, 0.1)
    assert write["rollout_read"] == {
        "phase": "rollout",
        "episode_index": 2,
        "tick": 2,
        "refill_requested": False,
        "refill_attempted": False,
        "chunk_arrived": False,
        "policy_chunk_seq": 1,
    }
    assert observation_rows(original)[2][FOLLOWUP] == write


def test_chunk_reader_reconstructs_the_proposal_on_the_timeout_hold(timeout_slot):
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    path, feed, step, _ = timeout_slot
    archive = path.with_name("chunks_000002.jsonl")
    feed.write_chunk_log(archive, 2)
    assert step.issue_outcome == "held"
    assert verify_chunk_log(archive, path)[2] == dict.fromkeys(JOINTS, 0.2)


@pytest.mark.parametrize(
    "field,value",
    [("phase", "record"), ("episode_index", 1), ("tick", 1), ("chunk_arrived", 0)],
)
def test_companion_rejects_conflicting_failed_read_identity_or_invalid_marks(
    timeout_slot, field, value
):
    path, _, _, _ = timeout_slot
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    rows[-1]["rollout_read"][field] = value
    with pytest.raises(ValueError):
        observation_rows(rows)
