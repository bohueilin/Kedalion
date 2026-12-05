"""Replay the production feed on fake devices from its two archived slot files."""

# ruff: noqa: F811 -- imported pytest fixtures are also function parameter names

import json
from dataclasses import replace

import pytest

from kedalion.bringup.policy_link import Delivery
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from tests.unit.bringup.test_eval_bundle import root as evaluation_root  # noqa: F401
from tests.unit.bringup.test_policy_feed import chunk, run, session
from tests.unit.bringup.test_rollout_driver import driver  # noqa: F401


def read_lines(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def archive(tmp_path, fake_bimanual, policy_fakes, step_clock, blend=(0.3, 0.7)):
    side = SidecarRobot(fake_bimanual, 5, 30, ["Present_Temperature"], clock=step_clock)
    path = tmp_path / "rollout_000000.jsonl"
    side.open_sidecar(path, "rollout", 0)
    robot, _, link, feed = session(tmp_path, side, policy_fakes, blend=blend)
    side._clock = link.clock
    responses = [
        None,
        Delivery(0, chunk([91, 0.1, 2.3, 1.7, 1.5, 0.4]), 4, 6),
        Delivery(1, chunk([93, 1.1, 5.3, 4.2, 1.2]), 7, 8),
        Delivery(2, chunk([93, 3.5, 1.3, 2.4]), 9, 12),
        Delivery(3, chunk([1.0]), 13, 17),  # entirely late
        Delivery(4, chunk([1, float("nan")]), 18, 22),  # refuses; older selection still pops
        Delivery(5, [], 23, 25),
    ]
    deliveries = iter(responses)

    def take():
        d = next(deliveries)
        if d is not None:
            assert link.pending[1] == d.tick
            link.pending = None
            origin = d.tick * link.clock.slot
            return replace(d, t_start_ns=origin + d.t_start_ns, t_end_ns=origin + d.t_end_ns)
        return None

    link.take = take
    steps = run(feed, robot, len(responses))
    side.close_sidecar()
    chunks = tmp_path / "chunks_000000.jsonl"
    assert not chunks.exists()
    assert hasattr(feed, "write_chunk_log"), "feed must archive its retained delivery evidence"
    feed.write_chunk_log(chunks, 0)
    return chunks, path, steps, feed


@pytest.mark.parametrize("blend", [(0.3, 0.7), None])
def test_slot_replays_nested_overlap_and_retains_refused_and_expired_actions(
    tmp_path, fake_bimanual, policy_fakes, step_clock, blend
):
    chunks, side, steps, feed = archive(tmp_path, fake_bimanual, policy_fakes, step_clock, blend)
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    rebuilt = verify_chunk_log(chunks, side)
    rows = read_lines(side)
    assert rebuilt == {row["tick"]: row["a_raw"] for row in rows}
    assert rebuilt[0] == rebuilt[6] == {}
    assert rebuilt[3]["left_shoulder_pan.pos"] == (
        0.3 * (0.3 * 1.7 + 0.7 * 5.3) + 0.7 * 3.5 if blend else 3.5
    )
    assert [(s.commit_seq, s.source_tick, s.horizon) for s in steps[3].sources] == (
        [(1, 0, 3), (2, 1, 2), (3, 2, 1)] if blend else [(3, 2, 1)]
    )
    assert [steps[t].issue_outcome for t in (0, 1, 5)] == ["no_action", "sent", "held"]
    assert rebuilt[5] != rows[5]["a_clamped"]  # held last target, retained raw proposal
    assert [d.disposition for d in feed.deliveries] == [
        "committed",
        "committed",
        "committed",
        "expired",
        "refused",
        "empty",
    ]
    ds = [row for row in read_lines(chunks) if row["kind"] == "delivery"]
    assert ds[0]["actions"][0]["left_shoulder_pan.pos"] == 91
    assert ds[0]["source_tick"] == 0 and ds[0]["arrival_tick"] == 1 and ds[0]["commit_seq"] == 1
    assert (ds[0]["t_start_ns"], ds[0]["t_end_ns"]) == (4, 6)
    assert ds[4]["commit_seq"] is None and ds[4]["refused"][0].startswith("CHUNK_INVALID:")
    assert ds[4]["actions"][1]["left_shoulder_pan.pos"] == "NaN"


@pytest.mark.parametrize("edit", ["source_value", "missing_parent", "extra_field", "truncated"])
def test_reader_refuses_planted_edits_even_if_body_digest_is_recomputed(
    tmp_path, fake_bimanual, policy_fakes, step_clock, edit
):
    chunks, side, _, _ = archive(tmp_path, fake_bimanual, policy_fakes, step_clock)
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    header, *body = read_lines(chunks)
    if edit == "source_value":
        body[0]["actions"][3]["left_shoulder_pan.pos"] = 7.0
    elif edit == "missing_parent":
        next(r for r in body if r["kind"] == "tick" and r["tick"] == 3)["sources"].pop(0)
    elif edit == "extra_field":
        body[0]["unspecified"] = True
    else:
        body.pop()
    data = b"".join(canonical_json_line(row) for row in body)
    header["body_sha256"] = sha256_hex(data)
    chunks.write_bytes(canonical_json_line(header) + data)
    with pytest.raises(ValueError):
        verify_chunk_log(chunks, side)


@pytest.mark.parametrize("mode", ["empty", "missing_tick", "other_slot", "missing_sidecar"])
def test_reader_fails_closed_on_incomplete_or_foreign_coverage(
    tmp_path, fake_bimanual, policy_fakes, step_clock, mode
):
    chunks, side, _, _ = archive(tmp_path, fake_bimanual, policy_fakes, step_clock)
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    rows = read_lines(side)
    if mode == "empty":
        chunks.write_bytes(b"")
    elif mode == "missing_tick":
        rows.pop(2)
    elif mode == "other_slot":
        rows[2]["episode_index"] = 1
    elif mode == "missing_sidecar":
        rows.clear()
    side.write_bytes(b"".join(canonical_json_line(r) for r in rows))
    with pytest.raises(ValueError):
        verify_chunk_log(chunks, side)


def test_failed_bus_poll_preserves_popped_selection_and_records_no_raw_write(
    tmp_path, fake_bimanual, policy_fakes, step_clock
):
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    side = SidecarRobot(fake_bimanual, 1, 30, ["Present_Temperature"], clock=step_clock)
    path = tmp_path / "rollout_000002.jsonl"
    side.open_sidecar(path, "rollout", 2)
    robot, _, _, feed = session(tmp_path, side, policy_fakes)
    side._clock = feed.link.clock
    run(feed, robot, 2)
    fake_bimanual.left_arm.bus.fail = True
    fake_bimanual.left_arm.bus.retries = 1
    step = run(feed, robot, 1)[0]
    side.close_sidecar()
    chunks = tmp_path / "chunks_000002.jsonl"
    feed.write_chunk_log(chunks, 2)
    assert [(s.source_tick, s.horizon) for s in step.sources] == [(0, 2)]
    assert step.issue_outcome == "no_write"
    assert verify_chunk_log(chunks, path)[2] == read_lines(path)[2]["a_raw"] == {}


@pytest.mark.parametrize(
    "field,bad",
    [
        ("policy_chunk_seq", "delete"),
        ("chunk_arrived", "delete"),
        ("policy_chunk_seq", True),
        ("t_send_end", False),
    ],
)
def test_reader_requires_the_actual_feed_marks_and_write_timestamp(
    tmp_path, fake_bimanual, policy_fakes, step_clock, field, bad
):
    chunks, side, _, _ = archive(tmp_path, fake_bimanual, policy_fakes, step_clock)
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    rows = read_lines(side)
    if bad == "delete":
        del rows[1][field]
    else:
        rows[1][field] = bad
    side.write_bytes(b"".join(canonical_json_line(r) for r in rows))
    with pytest.raises(ValueError):
        verify_chunk_log(chunks, side)


def test_delivery_snapshot_cannot_change_an_archived_raw_action(
    tmp_path, fake_bimanual, policy_fakes, step_clock
):
    _, side, _, feed = archive(tmp_path, fake_bimanual, policy_fakes, step_clock)
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    # A later analyst's annotation belongs to the exported snapshot.
    feed.deliveries[0].actions[1]["left_shoulder_pan.pos"] = 15.0
    another = tmp_path / "another.jsonl"
    feed.write_chunk_log(another, 0)
    assert verify_chunk_log(another, side)[1]["left_shoulder_pan.pos"] == 0.1


def test_interrupted_slot_keeps_deliveries_after_shutdown(
    tmp_path, driver, monkeypatch, evaluation_root, fake_bimanual, policy_fakes, step_clock
):
    import sys
    from types import SimpleNamespace

    from kedalion.bringup import eval_cli
    from kedalion.bringup.chunk_provenance import verify_chunk_log
    from kedalion.lerobot_adapters import session_end
    from tests.unit.bringup.test_slot_clock import archived, patch_driver

    actual_slot = driver._slot
    _, folder, args = archived(evaluation_root)
    calls = patch_driver(driver, monkeypatch, evaluation_root, folder, False, True)
    side = SidecarRobot(fake_bimanual, 5, 30, ["Present_Temperature"], clock=step_clock)
    sidecar_path = folder / "sidecar/rollout_000000.jsonl"
    chunks = folder / "sidecar/chunks_000000.jsonl"
    side.open_sidecar(sidecar_path, "rollout", 0)
    robot, _, _, feed = session(tmp_path, side, policy_fakes)
    side._clock = feed.link.clock
    robot.rollout_index = driver.KedalionGuarded(None).rollout_index = 0
    monkeypatch.setattr(driver, "PolicyFeed", lambda *a, **kw: feed)
    monkeypatch.setattr(driver, "Pacer", lambda *_: SimpleNamespace(wait=feed.link.clock.tick))
    monkeypatch.setattr(session_end, "_park_at_end", lambda *a, **kw: None)
    monkeypatch.setattr(
        sys.modules["lerobot.utils.feature_utils"], "build_dataset_frame", lambda *a, **kw: {}
    )

    def add_frame(_frame):
        assert not chunks.exists()
        if robot.ticks == 14:  # two accepted deliveries, including an overlapping selection
            raise RuntimeError("fixture recording interruption")

    dataset = SimpleNamespace(features={}, add_frame=add_frame)
    monkeypatch.setattr(
        driver, "_slot", lambda _r, f, _d, args, hz: actual_slot(robot, f, dataset, args, hz)
    )
    with pytest.raises(RuntimeError, match="fixture recording interruption"):
        eval_cli.run_slot(args, lambda cmd, log: driver.main(cmd[3:]))
    assert "finished" in calls
    assert chunks.is_file(), "the driver must flush chunk evidence after an interrupted slot"
    assert [r["source_tick"] for r in read_lines(chunks) if r["kind"] == "delivery"] == [0, 12]
    assert read_lines(chunks)[0]["sidecar_sha256"] == sha256_hex(sidecar_path.read_bytes())
    assert read_lines(chunks)[0]["slot_end"] == "interrupted"
    assert read_lines(chunks)[0]["planned_ticks"] > 14
    assert len(verify_chunk_log(chunks, sidecar_path)) == 14


@pytest.mark.parametrize(
    "change", ["same_tick", "duplicate_origin", "not_requested", "double_request"]
)
def test_only_one_earlier_accepted_request_can_originate_a_delivery(
    tmp_path, fake_bimanual, policy_fakes, step_clock, change
):
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    chunks, side, _, _ = archive(tmp_path, fake_bimanual, policy_fakes, step_clock)
    header, *body = read_lines(chunks)
    rows = read_lines(side)
    if change in {"same_tick", "duplicate_origin"}:
        # The empty delivery changes no coordinate; replay alone cannot authenticate its origin.
        body[5]["source_tick"] = 6 if change == "same_tick" else 4
    elif change == "not_requested":
        rows[5]["refill_requested"] = False
    else:
        # First reply arrives on tick 2, but the second request was accepted on tick 1.
        # Use an empty reply so this scenario cannot create a raw-coordinate discrepancy.
        body = [r for r in body if r["kind"] == "tick"]
        empty = {
            "kind": "delivery",
            "arrival_tick": 2,
            "source_tick": 0,
            "actions": [],
            "t_start_ns": 1,
            "t_end_ns": 2,
            "disposition": "empty",
            "commit_seq": None,
            "refused": [],
        }
        body = [empty] + body[:3]
        rows = rows[:3]
        for tick, r in enumerate(rows):
            r.update(
                refill_requested=tick < 2,
                chunk_arrived=tick == 2,
                policy_chunk_seq=None,
                a_raw={},
                flags=["NO_ACTION"],
            )
            body[tick + 1].update(sources=[], issue_outcome="no_action")
        header.update(n_deliveries=1, n_ticks=3)
    data = b"".join(canonical_json_line(r) for r in body)
    header["body_sha256"] = sha256_hex(data)
    chunks.write_bytes(canonical_json_line(header) + data)
    side.write_bytes(b"".join(canonical_json_line(r) for r in rows))
    with pytest.raises(ValueError, match="request|in.flight"):
        verify_chunk_log(chunks, side)


@pytest.mark.parametrize("bad", [None, {}, {"left_gripper.pos": 10.0}, {"left_gripper.pos": True}])
def test_verified_raw_requires_a_complete_observed_guard_write(
    tmp_path, fake_bimanual, policy_fakes, step_clock, bad
):
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    chunks, side, _, _ = archive(tmp_path, fake_bimanual, policy_fakes, step_clock)
    rows = read_lines(side)
    if bad is None:
        del rows[5]["a_clamped"]
    else:
        rows[5]["a_clamped"] = bad
    side.write_bytes(b"".join(canonical_json_line(r) for r in rows))
    with pytest.raises(ValueError, match="issued target"):
        verify_chunk_log(chunks, side)


def test_failed_archive_flush_leaves_no_partial_file_and_retry_preserves_previous_evidence(
    tmp_path, fake_bimanual, policy_fakes, step_clock, monkeypatch
):
    import os

    from kedalion.bringup.chunk_provenance import verify_chunk_log

    _, side, _, feed = archive(tmp_path, fake_bimanual, policy_fakes, step_clock)
    dest = tmp_path / "retry.jsonl"

    def storage_error(fd):
        assert not dest.exists()
        raise OSError("disk full")

    with monkeypatch.context() as m:
        m.setattr(os, "fsync", storage_error)
        with pytest.raises(OSError, match="disk full"):
            feed.write_chunk_log(dest, 0)
    assert not dest.exists()
    feed.write_chunk_log(dest, 0)
    assert len(verify_chunk_log(dest, side)) == 7
    original = dest.read_bytes()
    with pytest.raises(FileExistsError):
        feed.write_chunk_log(dest, 3)
    assert dest.read_bytes() == original


@pytest.mark.parametrize(
    "granted,interrupted,expected", [(True, False, 4), (False, False, 3), (True, True, None)]
)
def test_archive_failure_is_observable_after_shutdown_and_preserves_existing_failure(
    driver, evaluation_root, monkeypatch, granted, interrupted, expected, capsys
):
    from types import SimpleNamespace

    from kedalion.bringup import eval_cli
    from tests.unit.bringup.test_slot_clock import archived, patch_driver

    evidence, folder, args = archived(evaluation_root)
    args.observe_clock = True
    calls = patch_driver(driver, monkeypatch, evaluation_root, folder, granted, interrupted)
    driver.KedalionGuarded(None).rollout_index = 0

    def failed_write(path, index, **kwargs):
        assert "finished" in calls
        raise OSError("fixture disk full")

    monkeypatch.setattr(
        driver, "PolicyFeed", lambda *a, **kw: SimpleNamespace(write_chunk_log=failed_write)
    )
    if interrupted:
        with pytest.raises(RuntimeError, match="interrupted fixture"):
            eval_cli.run_slot(args, lambda cmd, log: driver.main(cmd[3:]))
    else:
        assert eval_cli.run_slot(args, lambda cmd, log: driver.main(cmd[3:])) == expected
    assert (evidence / "logs/slot_000.clock.json").is_file()
    events = [
        json.loads(line) for line in capsys.readouterr().out.splitlines() if line.startswith("{")
    ]
    assert {
        "event": "CHUNK_PROVENANCE_UNAVAILABLE",
        "episode_index": 0,
        "error": "OSError",
        "detail": "fixture disk full",
    } in events


def test_camera_read_error_followed_by_unidentified_guard_row_refuses_replay(
    tmp_path, fake_bimanual, policy_fakes, step_clock
):
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    side = SidecarRobot(fake_bimanual, 1, 30, ["Present_Temperature"], clock=step_clock)
    path = tmp_path / "rollout_000000.jsonl"
    side.open_sidecar(path, "rollout", 0)
    robot, _, _, feed = session(tmp_path, side, policy_fakes)
    side._clock = feed.link.clock
    run(feed, robot, 2)

    def missing():
        raise TimeoutError("camera timeout")

    fake_bimanual.get_observation = missing
    run(feed, robot, 1)
    side.close_sidecar()
    rows = read_lines(path)
    assert len(rows) == 4 and "tick" not in rows[-1]
    rows[-1].pop("rollout_read", None)  # historical companion without request/selection evidence
    path.write_bytes(b"".join(canonical_json_line(r) for r in rows))
    chunks = tmp_path / "chunks_000000.jsonl"
    feed.write_chunk_log(chunks, 0)
    with pytest.raises(ValueError, match="coverage"):
        verify_chunk_log(chunks, path)


def test_a_claimed_full_duration_must_cover_all_planned_ticks(
    tmp_path, fake_bimanual, policy_fakes, step_clock
):
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    chunks, side, *_ = archive(tmp_path, fake_bimanual, policy_fakes, step_clock)
    header, *body = read_lines(chunks)
    assert header.get("slot_end") == "unreported"
    header.update(slot_end="duration_elapsed", planned_ticks=8)
    chunks.write_bytes(b"".join(canonical_json_line(r) for r in [header, *body]))
    with pytest.raises(ValueError, match="duration|planned"):
        verify_chunk_log(chunks, side)


@pytest.mark.parametrize(
    "edit", ["initial_key", "initial_value", "held_arm", "held_gripper", "clamp"]
)
def test_replayed_issued_goals_agree_with_observation_latch_and_sidecar_clamp(
    tmp_path, fake_bimanual, policy_fakes, step_clock, edit
):
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    chunks, side, _, _ = archive(tmp_path, fake_bimanual, policy_fakes, step_clock)
    rows = read_lines(side)
    if edit == "initial_key":
        rows[0]["a_clamped"] = {"left_shoulder_pan.pos": 0}
    elif edit == "initial_value":
        rows[0]["a_clamped"]["left_shoulder_pan.pos"] = 4
    elif edit == "clamp":
        rows[1]["clamped"] = ["left_shoulder_pan.pos"]
    else:
        key = "left_shoulder_pan.pos" if edit == "held_arm" else "left_gripper.pos"
        rows[5]["a_clamped"][key] = 19.0
        rows[5]["clamped"] = sorted(
            k for k, v in rows[5]["a_raw"].items() if v != rows[5]["a_clamped"][k]
        )
    side.write_bytes(b"".join(canonical_json_line(r) for r in rows))
    with pytest.raises(ValueError, match="target|clamp"):
        verify_chunk_log(chunks, side)


@pytest.mark.parametrize("field", ["early", "late", "missing_read_end"])
def test_delivery_time_is_bounded_by_observed_request_and_arrival(
    tmp_path, fake_bimanual, policy_fakes, step_clock, field
):
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    chunks, side, _, _ = archive(tmp_path, fake_bimanual, policy_fakes, step_clock)
    header, *body = read_lines(chunks)
    rows = read_lines(side)
    delivery = body[1]
    if field == "early":
        delivery["t_start_ns"] = rows[1]["t_bus_read_end"] - 1
        delivery["t_end_ns"] = rows[1]["t_bus_read_end"]
    elif field == "late":
        delivery["t_end_ns"] = rows[2]["t_send_start"] + 1
    else:
        del rows[1]["t_bus_read_end"]
    data = b"".join(canonical_json_line(r) for r in body)
    header["body_sha256"] = sha256_hex(data)
    chunks.write_bytes(canonical_json_line(header) + data)
    side.write_bytes(b"".join(canonical_json_line(r) for r in rows))
    with pytest.raises(ValueError, match="timing|timestamp"):
        verify_chunk_log(chunks, side)


def test_terminal_suppressed_write_keeps_a_clock_bound_on_the_delivery(
    tmp_path, fake_bimanual, policy_fakes, step_clock
):
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    side = SidecarRobot(fake_bimanual, 30, 30, [], clock=step_clock)
    path = tmp_path / "rollout_000001.jsonl"
    side.open_sidecar(path, "rollout", 1)
    robot, _, link, feed = session(tmp_path, side, policy_fakes)
    side._clock = link.clock
    run(feed, robot, 1)
    fake_bimanual.obs_error = ConnectionError("fixture lost bus")
    step = feed.step(robot)
    side.close_sidecar()
    chunks = tmp_path / "chunks_000001.jsonl"
    feed.write_chunk_log(chunks, 1, slot_end="supervisor_stopped", planned_ticks=20)
    assert step.issue_outcome == "no_write" and step.arrived == 0
    assert verify_chunk_log(chunks, path)[1] == {}
    header, delivery, *rest = read_lines(chunks)
    delivery["t_end_ns"] = link.clock() + 1
    data = b"".join(canonical_json_line(r) for r in [delivery, *rest])
    header["body_sha256"] = sha256_hex(data)
    chunks.write_bytes(canonical_json_line(header) + data)
    with pytest.raises(ValueError, match="timing|timestamp"):
        verify_chunk_log(chunks, path)


def test_estop_during_feed_tick_retains_no_write_without_issuing_another_goal(
    tmp_path, fake_bimanual, policy_fakes, step_clock
):
    from kedalion.bringup.chunk_provenance import verify_chunk_log
    from kedalion.safety.states import State

    path = tmp_path / "rollout_000000.jsonl"
    chunks = tmp_path / "chunks_000000.jsonl"
    side = SidecarRobot(fake_bimanual, 5, 30, [], clock=step_clock)
    side.open_sidecar(path, "rollout", 0)
    cut = False
    robot, supervisor, link, feed = session(tmp_path, side, policy_fakes, estop_open=lambda: cut)
    side._clock = link.clock
    run(feed, robot, 2)
    before = list(fake_bimanual.sent)
    cut = True
    step = feed.step(robot)
    side.close_sidecar()
    feed.write_chunk_log(chunks, 0, slot_end="supervisor_stopped", planned_ticks=20)
    assert supervisor.state is State.E_STOP_ACTIVE and fake_bimanual.sent == before
    assert step.sources and step.issue_outcome == "no_write"
    assert robot.ticks == 3 and verify_chunk_log(chunks, path)[2] == {}
    terminal = read_lines(path)[-1]
    assert terminal["flags"] == ["TORQUE_OFF_E_STOP_ACTIVE"]
    assert terminal["t_send_start"] is None and terminal["t_send_end"] is None


def test_recorded_pinch_opens_the_jaw_while_the_arm_holds(
    tmp_path, fake_bimanual, policy_fakes, step_clock
):
    from kedalion.bringup.chunk_provenance import verify_chunk_log
    from kedalion.bringup.pinch import PinchLatch
    from tests.unit.bringup.test_pinch import MEASURED

    original_read = fake_bimanual.left_arm.bus.sync_read

    def high_current(register, *args, **kwargs):
        values = original_read(register, *args, **kwargs)
        if register == "Present_Current":
            values["gripper"] = 400
        return values

    fake_bimanual.left_arm.bus.sync_read = high_current
    side = SidecarRobot(fake_bimanual, 30, 1, ["Present_Current"], clock=step_clock)
    sidecar = tmp_path / "rollout_000000.jsonl"
    chunks = tmp_path / "chunks_000000.jsonl"
    side.open_sidecar(sidecar, "rollout", 0)
    robot, supervisor, link, feed = session(tmp_path, side, policy_fakes)
    side._clock = link.clock
    supervisor.pinch = PinchLatch(MEASURED)
    closing = [{"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 0.0}] * 25
    for _ in range(36):
        feed.step(robot, probe=closing)
        link.clock.tick()
        if "PINCH_RELEASE" in side.last_tick["flags"]:
            break
    assert "PINCH_RELEASE" in side.last_tick["flags"]
    assert side.last_tick["a_clamped"] == {"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 30.0}
    side.close_sidecar()
    feed.write_chunk_log(chunks, 0)
    assert verify_chunk_log(chunks, sidecar)[robot.ticks - 1] == closing[0]


def test_v1_files_without_receipt_time_use_the_observed_write_bound(
    tmp_path, fake_bimanual, policy_fakes, step_clock
):
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    chunks, side, _, _ = archive(tmp_path, fake_bimanual, policy_fakes, step_clock)
    header, *body = read_lines(chunks)
    for row in body:
        if row["kind"] == "delivery":
            del row["t_taken_ns"]
    data = b"".join(canonical_json_line(r) for r in body)
    header["body_sha256"] = sha256_hex(data)
    chunks.write_bytes(canonical_json_line(header) + data)
    assert len(verify_chunk_log(chunks, side)) == 7


def test_published_slot_binds_exact_sidecar_bytes_across_same_numbered_sessions(
    tmp_path, fake_bimanual, policy_fakes, step_clock
):
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    old, side, _, feed = archive(tmp_path, fake_bimanual, policy_fakes, step_clock)
    other = tmp_path / "second-session" / side.name
    other.parent.mkdir()
    rows = read_lines(side)
    rows[-1]["t_send_end"] += 1  # same slot number, proposals, latch and observed outcomes
    other.write_bytes(b"".join(canonical_json_line(r) for r in rows))
    assert verify_chunk_log(old, side) == verify_chunk_log(old, other)  # historical unbound pair
    bound = tmp_path / "bound.jsonl"
    feed.write_chunk_log(bound, 0, sidecar_path=side)
    assert read_lines(bound)[0]["sidecar_sha256"] == sha256_hex(side.read_bytes())
    assert len(verify_chunk_log(bound, side)) == 7
    with pytest.raises(ValueError, match="sidecar digest"):
        verify_chunk_log(bound, other)


def test_torque_off_evidence_cannot_claim_a_completed_policy_write(
    tmp_path, fake_bimanual, policy_fakes, step_clock
):
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    chunks, side, _, _ = archive(tmp_path, fake_bimanual, policy_fakes, step_clock)
    rows = read_lines(side)
    rows[1]["flags"].append("TORQUE_OFF_E_STOP_ACTIVE")
    side.write_bytes(b"".join(canonical_json_line(r) for r in rows))
    with pytest.raises(ValueError, match="write"):
        verify_chunk_log(chunks, side)


@pytest.mark.parametrize("unwritable_sidecar", [False, True, "failed_read"])
def test_estop_release_read_failure_keeps_primary_error_and_disposition(
    tmp_path, fake_bimanual, policy_fakes, step_clock, unwritable_sidecar
):
    from kedalion.bringup.chunk_provenance import verify_chunk_log
    from kedalion.safety.states import State

    path = tmp_path / "rollout_000000.jsonl"
    chunks = tmp_path / "chunks_000000.jsonl"
    side = SidecarRobot(fake_bimanual, 5, 30, [], clock=step_clock)
    side.open_sidecar(path, "rollout", 0)
    cut = False

    def release(state):
        assert state is State.E_STOP_ACTIVE
        if unwritable_sidecar == "failed_read":
            side._file.close()
            side._file = path.open("rb")
        fake_bimanual.left_arm.bus.sync_read("Torque_Enable", normalize=False)

    robot, supervisor, link, feed = session(
        tmp_path, side, policy_fakes, release=release, estop_open=lambda: cut
    )
    side._clock = link.clock
    probe = [{"left_gripper.pos": 10.0, "left_shoulder_pan.pos": tick / 10} for tick in range(25)]
    feed.step(robot, probe=probe)
    link.clock.tick()
    run(feed, robot, 1)
    before = list(fake_bimanual.sent)
    cut = True
    fake_bimanual.left_arm.bus.fail = True
    if unwritable_sidecar == "failed_read":
        fake_bimanual.obs_error = ConnectionError("fixture bus loss")
    if unwritable_sidecar is True:
        side._file.close()
        side._file = path.open("rb")  # fail terminal write, retaining earlier successful records
    with pytest.raises(ConnectionError, match="no status packet") as exc:
        feed.step(robot)
    side.close_sidecar()

    assert supervisor.state is State.E_STOP_ACTIVE and not robot.torque_released
    assert fake_bimanual.sent == before and robot.ticks == 3
    feed.write_chunk_log(chunks, 0, slot_end="interrupted", planned_ticks=20, sidecar_path=path)
    header, *rest = read_lines(chunks)
    assert header["slot_end"] == "interrupted" and header["n_ticks"] == 3
    assert rest[-1]["issue_outcome"] == "interrupted" and rest[-1]["sources"]
    with pytest.raises(ValueError):
        verify_chunk_log(chunks, path)
    from kedalion.bringup.chunk_provenance import report_chunk_replay

    rebuilt, end = report_chunk_replay(chunks.read_bytes(), path.read_bytes())
    assert list(rebuilt) == [0, 1]
    assert end["interrupted_tick"] == 2
    assert end["terminal_state"] == (None if unwritable_sidecar else "E_STOP_ACTIVE")
    assert end["release_confirmed"] is (None if unwritable_sidecar else False)
    assert end["goal_written"] is (None if unwritable_sidecar else False)
    rows = read_lines(path)
    if unwritable_sidecar:
        assert len(rows) == (3 if unwritable_sidecar == "failed_read" else 2)
        assert any("UnsupportedOperation" in s for s in exc.value.__notes__)
        if unwritable_sidecar == "failed_read":
            assert rows[-1]["flags"] == ["READ_FAIL"]
        for removed in (0, 1):
            shortened = b"".join(canonical_json_line(r) for i, r in enumerate(rows) if i != removed)
            forged = canonical_json_line(header | {"sidecar_sha256": sha256_hex(shortened)})
            forged += b"".join(canonical_json_line(r) for r in rest)
            with pytest.raises(ValueError):
                report_chunk_replay(forged, shortened)
        rest[-2]["terminal_writer_failed"] = True
        forged_body = b"".join(canonical_json_line(r) for r in rest)
        forged = (
            canonical_json_line(header | {"body_sha256": sha256_hex(forged_body)}) + forged_body
        )
        with pytest.raises(ValueError, match="writer"):
            report_chunk_replay(forged, path.read_bytes())
    else:
        terminal = rows[-1]
        assert terminal["selected_proposal"] == probe[2]
        assert terminal["tick"] == 2 and not terminal["a_raw"] and not terminal["a_clamped"]
        assert set(terminal["flags"]) == {"TORQUE_OFF_E_STOP_ACTIVE", "TORQUE_RELEASE_UNCONFIRMED"}
        assert terminal["t_send_start"] is terminal["t_send_end"] is None


def test_failed_bus_read_refill_matches_delivery_to_actual_sender(
    tmp_path, fake_bimanual, policy_fakes
):
    from kedalion.bringup.chunk_provenance import verify_chunk_log

    side = SidecarRobot(fake_bimanual, 30, 30, [])
    path = tmp_path / "rollout.jsonl"
    side.open_sidecar(path, "rollout", 1)
    robot, _, link, feed = session(tmp_path, side, policy_fakes)
    side._clock = link.clock
    feed.step(robot, probe=chunk([0.1] * 3))
    link.clock.tick()
    fake_bimanual.obs_error = ConnectionError("fixture bus loss")
    first, second = run(feed, robot, 2)
    assert first.requested and second.arrived == 1
    side.close_sidecar()
    archive = tmp_path / "chunks.jsonl"
    feed.write_chunk_log(
        archive, 1, slot_end="supervisor_stopped", planned_ticks=20, sidecar_path=path
    )
    assert verify_chunk_log(archive, path)[2] == {}
    header, *body = read_lines(archive)
    delivery = next(row for row in body if row["kind"] == "delivery" and row["arrival_tick"] == 2)
    delivery["source_tick"] = 0
    payload = b"".join(canonical_json_line(row) for row in body)
    archive.write_bytes(
        canonical_json_line(header | {"body_sha256": sha256_hex(payload)}) + payload
    )
    with pytest.raises(ValueError, match="in-flight request"):
        verify_chunk_log(archive, path)


def test_ordinary_torque_off_state_bound_at_sample_time(
    tmp_path, fake_bimanual, policy_fakes, monkeypatch
):
    from functools import partial

    from kedalion.bringup.rollout_journal import normalize
    from kedalion.bringup.slot_custody import _artifact
    from kedalion.safety.machine import SupervisorMachine
    from tests.unit.bringup import test_policy_feed

    path = tmp_path / "rollout_000001.jsonl"
    side = SidecarRobot(fake_bimanual, 30, 30, [], clock=lambda: 0)
    monkeypatch.setattr(
        test_policy_feed,
        "SupervisorMachine",
        partial(SupervisorMachine, mono_ns=side.capture_time_ns),
    )
    side.open_sidecar(path, "rollout", 1)
    cut = False
    robot, supervisor, link, feed = session(tmp_path, side, policy_fakes, estop_open=lambda: cut)
    side._clock = link.clock
    run(feed, robot, 2)
    cut = True
    run(feed, robot, 1)
    side.close_sidecar()
    rows = read_lines(path)
    final = rows[-1]
    assert final["flags"] == ["TORQUE_OFF_E_STOP_ACTIVE"]
    transitions = tmp_path / "transitions.jsonl"
    capture = _artifact(transitions, "transitions", side, None, supervisor)
    chain = transitions.read_bytes()

    def replay():
        return normalize(rows, chain, observed_through_ns=capture["observed_through_ns"])[0][-1]

    assert replay()["terminal_state_evidence"] == "verified"
    assert normalize(rows, None)[0][-1]["terminal_state_evidence"] == "no_transition_source"
    stamp = final.pop("t_state_sample_ns")
    assert "terminal_state_evidence" not in replay()
    final["t_state_sample_ns"] = stamp
    final["flags"] = ["TORQUE_OFF_PARKED"]
    with pytest.raises(ValueError, match="state differs"):
        replay()
    final["t_state_sample_ns"] = final["t_bus_read_end"] - 1
    with pytest.raises(ValueError, match="sample"):
        replay()


@pytest.mark.parametrize("failed_read", [False, True])
@pytest.mark.parametrize("callback_raises", [False, True])
def test_terminal_flush_raises_after_complete_line(
    tmp_path, fake_bimanual, policy_fakes, failed_read, callback_raises
):
    from kedalion.bringup.chunk_provenance import report_chunk_replay, verify_chunk_bytes

    path = tmp_path / "rollout.jsonl"
    side = SidecarRobot(fake_bimanual, 30, 30, [])
    side.open_sidecar(path, "rollout", 1)
    stream = side._file

    class LateFailure:
        failed = False

        def __getattr__(self, name):
            return getattr(stream, name)

        def flush(self):
            stream.flush()
            if not self.failed:
                self.failed = True
                raise OSError("late flush failure")

    cut = False

    def release(_state):
        side._file = LateFailure()
        if callback_raises:
            raise ConnectionError("release failed")

    robot, _, link, feed = session(
        tmp_path, side, policy_fakes, release=release, estop_open=lambda: cut
    )
    side._clock = link.clock
    run(feed, robot, 2)
    cut = True
    if failed_read:
        fake_bimanual.obs_error = ConnectionError("lost bus")
    with pytest.raises(OSError, match="release failed|late flush failure"):
        feed.step(robot)
    side.close_sidecar()
    archive = tmp_path / "chunks.jsonl"
    feed.write_chunk_log(archive, 1, slot_end="interrupted", planned_ticks=20, sidecar_path=path)
    raw, chunks = path.read_bytes(), archive.read_bytes()
    assert len(raw.splitlines()) == 3 + failed_read
    assert json.loads(raw.splitlines()[-1])["release_confirmed"] is (not callback_raises)
    with pytest.raises(ValueError):
        verify_chunk_bytes(chunks, raw)
    rebuilt, outcome = report_chunk_replay(chunks, raw)
    assert list(rebuilt) == [0, 1]
    assert outcome == dict(
        status="interrupted",
        interrupted_tick=2,
        terminal_writer_failed=True,
        terminal_state=None,
        release_confirmed=None,
        release_error=None,
        goal_written=None,
    )
    header, *body = chunks.splitlines(keepends=True)
    lines = raw.splitlines(keepends=True)
    last = json.loads(lines[-1])
    last["selected_proposal"] = {"forged.pos": 17}
    contradictory = b"".join(lines[:-1]) + canonical_json_line(last)
    rebound = canonical_json_line(
        json.loads(header) | {"sidecar_sha256": sha256_hex(contradictory)}
    )
    with pytest.raises(ValueError):
        report_chunk_replay(rebound + b"".join(body), contradictory)
    for surplus in (b'{"tick":', canonical_json_line({"tick": 3})):
        forged = raw + surplus
        rebound = canonical_json_line(json.loads(header) | {"sidecar_sha256": sha256_hex(forged)})
        with pytest.raises(ValueError):
            report_chunk_replay(rebound + b"".join(body), forged)
