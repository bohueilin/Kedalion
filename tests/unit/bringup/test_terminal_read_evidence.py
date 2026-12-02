"""A flushed read, a selected proposal and a failing release belong to one control period."""

import json
import shutil

import pytest

from kedalion.bringup.chunk_provenance import verify_chunk_log
from kedalion.bringup.eval_bundle import rollout_record, timing_failures
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.evidence.hold_resend import observation_rows
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from tests.unit.bringup.test_policy_feed import REPO, chunk, session


@pytest.fixture(params=[TimeoutError, ConnectionError])
def compound_slot(tmp_path, fake_bimanual, policy_fakes, step_clock, request):
    path = tmp_path / "sidecar/rollout_000001.jsonl"
    side = SidecarRobot(fake_bimanual, 30, 30, [], clock=step_clock)
    side.open_sidecar(path, "rollout", 1)
    cut = False
    original = None

    def release(state):
        nonlocal original
        original = path.read_bytes()
        assert json.loads(original.splitlines()[-1])["flags"] == ["READ_FAIL"]
        bus = fake_bimanual.left_arm.bus
        bus.retries = 1  # a later read-back retry belongs to release, not to the observation
        bus.sync_read("Status")
        raise ConnectionError("fixture torque readback unavailable")

    robot, _, link, feed = session(
        tmp_path, side, policy_fakes, release=release, estop_open=lambda: cut
    )
    side._clock = link.clock
    probe = chunk([tick / 10 for tick in range(25)])
    feed.step(robot, probe=probe)
    link.clock.tick()
    feed.step(robot)
    link.clock.tick()
    writes = list(fake_bimanual.sent)
    fake_bimanual.obs_error = request.param("fixture observation failed")
    cut = True
    with pytest.raises(ConnectionError, match="fixture torque readback unavailable"):
        feed.step(robot)
    side.close_sidecar()
    assert fake_bimanual.sent == writes and not robot.torque_released and robot.ticks == 3
    archive = tmp_path / "chunks_000001.jsonl"
    feed.write_chunk_log(archive, 1, slot_end="interrupted", planned_ticks=20, sidecar_path=path)
    return path, archive, original, probe[2]


def test_compound_failure_appends_terminal_cause_without_rewriting_read(compound_slot):
    path, archive, original, selected = compound_slot
    payload = path.read_bytes()
    assert payload.startswith(original)
    companion = json.loads(payload[len(original) :])
    assert companion["kind"] == "terminal_after_read"
    assert (
        companion["rollout_read"]["tick"] == 2 and companion["rollout_read"]["episode_index"] == 1
    )
    assert companion["release_error"] == "ConnectionError: fixture torque readback unavailable"
    assert companion["selected_proposal"] == selected
    assert (
        companion["read_retry_count"] == json.loads(original.splitlines()[-1])["read_retry_count"]
    )
    assert companion["release_retry_count"] == {"left": 1, "right": 0}
    assert set(companion["flags"]) == {"TORQUE_OFF_E_STOP_ACTIVE", "TORQUE_RELEASE_UNCONFIRMED"}
    assert companion["t_send_start"] is companion["t_send_end"] is None
    assert companion["a_clamped"] == companion["a_raw"] == {}
    rows = [json.loads(line) for line in payload.splitlines()]
    assert len(observation_rows(rows)) == 3
    choices = [json.loads(line) for line in archive.read_bytes().splitlines()]
    assert choices[0]["slot_end"] == choices[-1]["issue_outcome"] == "interrupted"
    with pytest.raises(ValueError, match="interrupted"):
        verify_chunk_log(archive, path)
    # Even an internally rehashed chunk file cannot upgrade this sidecar to completion.
    choices[-1]["issue_outcome"] = "no_write"
    body = b"".join(canonical_json_line(row) for row in choices[1:])
    choices[0].update(slot_end="duration_elapsed", planned_ticks=3, body_sha256=sha256_hex(body))
    forged = archive.with_name("forged.jsonl")
    forged.write_bytes(canonical_json_line(choices[0]) + body)
    with pytest.raises(ValueError, match="interrupted"):
        verify_chunk_log(forged, path)


def test_launcher_counts_failed_period_once_and_preserves_faults(compound_slot, tmp_path):
    path, _, _, _ = compound_slot
    slot = {"order": 1, "bundle": "A", "ic_id": "test", "alias": "test"}
    (tmp_path / "calibration").mkdir()
    (tmp_path / "calibration/manifest.json").write_text("{}")
    shutil.copytree(REPO / "configs/gates", tmp_path / "configs/gates")
    record = rollout_record(tmp_path, slot, "0" * 64, "session", "", 4, path)
    assert record["timing"]["ticks"] == 3
    assert record["timing"]["rollout_journal"]["raw_lines"] == 4
    assert record["hold_flags"] == ["READ_FAIL", "TORQUE_OFF_E_STOP_ACTIVE"]
    assert timing_failures(record, path.read_bytes()) == []


def test_reader_rejects_false_terminal_companions(compound_slot):
    path, _, _, _ = compound_slot
    for mutate in (
        lambda c: c["rollout_read"].update(episode_index=2),
        lambda c: c["rollout_read"].update(tick=1),
        lambda c: c.update(t_send_end=123),
        lambda c: c.update(a_clamped={"left_shoulder_pan.pos": 2.0}),
        lambda c: c.update(flags=["TORQUE_OFF_E_STOP_ACTIVE"]),
        lambda c: c.update(t_terminal_ns=0),
        lambda c: c.update(release_error=""),
        lambda c: c["flags"].insert(0, "HOLD_FRAME_STALE"),
        lambda c: c.update(selected_proposal={}),
        lambda c: c["selected_proposal"].update(unexpected=0.0),
        lambda c: c["read_retry_count"].update(left=999),
        lambda c: c["release_retry_count"].update(right=-1),
    ):
        rows = [json.loads(line) for line in path.read_bytes().splitlines()]
        mutate(rows[-1])
        with pytest.raises(ValueError):
            observation_rows(rows)
    for order in ([0, 1, 3, 2], [0, 1, 2, 3, 3], [0, 1, 2, 3, 0]):
        rows = [json.loads(line) for line in path.read_bytes().splitlines()]
        with pytest.raises(ValueError):
            observation_rows([rows[index] for index in order])


def test_first_observation_failure_has_only_the_failed_read(tmp_path, fake_bimanual, policy_fakes):
    path = tmp_path / "rollout_000001.jsonl"
    side = SidecarRobot(fake_bimanual, 30, 30, [])
    side.open_sidecar(path, "rollout", 1)
    robot, _, _, feed = session(
        tmp_path, side, policy_fakes, release=lambda _: pytest.fail("unexpected release")
    )
    fake_bimanual.obs_error = ConnectionError("fixture first read failed")
    with pytest.raises(ConnectionError, match="fixture first read failed"):
        feed.step(robot)
    side.close_sidecar()
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    assert len(rows) == 1 and rows[0]["flags"] == ["READ_FAIL"]
    assert not fake_bimanual.sent and not robot.torque_released


@pytest.mark.parametrize("unwritable", [False, True])
def test_held_selection_and_failed_companion_write(
    tmp_path, fake_bimanual, policy_fakes, unwritable
):
    path = tmp_path / "rollout_000001.jsonl"
    side = SidecarRobot(fake_bimanual, 30, 30, [])
    side.open_sidecar(path, "rollout", 1)
    cut = False

    def release(_):
        if unwritable:
            side._file.close()
            side._file = path.open("rb")
        raise ConnectionError("fixture torque readback unavailable")

    robot, _, link, feed = session(
        tmp_path, side, policy_fakes, release=release, estop_open=lambda: cut
    )
    link.kill()
    feed.step(robot)
    cut = True
    fake_bimanual.obs_error = TimeoutError("fixture failed read")
    with pytest.raises(ConnectionError, match="fixture torque readback unavailable") as exc:
        feed.step(robot)
    side.close_sidecar()
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    assert len(fake_bimanual.sent) == 1
    if unwritable:
        assert len(rows) == 2 and rows[-1]["flags"] == ["READ_FAIL"]
        assert "UnsupportedOperation" in " ".join(exc.value.__notes__)
    else:
        assert (
            rows[-1]["selected_proposal"] == {}
            and rows[-1]["rollout_read"]["policy_chunk_seq"] is None
        )
        assert len(observation_rows(rows)) == 2
