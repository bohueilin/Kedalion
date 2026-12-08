"""A flushed read, a selected proposal and a failing release belong to one control period."""

import json
import shutil

import pytest

from kedalion.bringup.chunk_provenance import verify_chunk_log
from kedalion.bringup.eval_bundle import rollout_record, timing_failures
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.evidence.hold_resend import observation_rows
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from tests.unit.bringup.test_eval_bundle import root as evaluation_root  # noqa: F401
from tests.unit.bringup.test_policy_feed import REPO, chunk, session


@pytest.fixture(params=[TimeoutError, ConnectionError])
def compound_slot(tmp_path, fake_bimanual, policy_fakes, monkeypatch, request):
    return _capture_compound(tmp_path, fake_bimanual, policy_fakes, monkeypatch, request.param)


def _capture_compound(
    tmp_path,
    fake_bimanual,
    policy_fakes,
    monkeypatch,
    error_type,
    *,
    production_clocks=False,
    episode=1,
    publish=None,
    skew=False,
):
    from functools import partial

    from kedalion.bringup.slot_custody import _artifact
    from kedalion.safety.machine import SupervisorMachine
    from tests.unit.bringup import test_policy_feed

    path = tmp_path / f"sidecar/rollout_{episode:06d}.jsonl"
    side = SidecarRobot(fake_bimanual, 30, 30, [])
    if production_clocks:
        import time

        class PolicyClock:
            def __init__(self, slot_ns):
                self.slot = slot_ns

            @property
            def now(self):
                return time.perf_counter_ns()

            def __call__(self):
                return self.now

            def tick(self):
                pass  # real clocks already advance between control steps

        policy_fakes = PolicyClock, policy_fakes[1]
        if skew:
            monkeypatch.setattr(
                test_policy_feed,
                "SupervisorMachine",
                partial(SupervisorMachine, mono_ns=lambda: time.monotonic_ns() + 10**12),
            )
    else:
        side._clock = lambda: 0
        monkeypatch.setattr(
            test_policy_feed,
            "SupervisorMachine",
            partial(SupervisorMachine, mono_ns=side.capture_time_ns),
        )
    side.open_sidecar(path, "rollout", episode)
    cut = False
    original = None

    def release(state):
        nonlocal original
        original = path.read_bytes()
        assert json.loads(original.splitlines()[-1])["flags"] == ["READ_FAIL"]
        bus = fake_bimanual.left_arm.bus
        bus.retries = 1  # a later read-back retry belongs to release, not to the observation
        bus.sync_read("Status")
        link.clock.tick()  # The callback fails after the last E_STOP transition.
        raise ConnectionError("fixture torque readback unavailable")

    robot, supervisor, link, feed = session(
        tmp_path, side, policy_fakes, release=release, estop_open=lambda: cut
    )
    if not production_clocks:
        side._clock = link.clock
    probe = chunk([tick / 10 for tick in range(25)])
    feed.step(robot, probe=probe)
    link.clock.tick()
    feed.step(robot)
    link.clock.tick()
    writes = list(fake_bimanual.sent)
    fake_bimanual.obs_error = error_type("fixture observation failed")
    cut = True
    with pytest.raises(ConnectionError, match="fixture torque readback unavailable"):
        feed.step(robot)
    side.close_sidecar()
    assert fake_bimanual.sent == writes and not robot.torque_released and robot.ticks == 3
    archive = tmp_path / f"chunks_{episode:06d}.jsonl"
    feed.write_chunk_log(
        archive, episode, slot_end="interrupted", planned_ticks=20, sidecar_path=path
    )
    link.clock.tick()  # The worker observes the closed machine after release handling.
    transitions = tmp_path / "transitions.jsonl"
    capture = _artifact(transitions, "transitions", side, None, supervisor)
    if publish:
        publish(side, supervisor, archive, transitions)
    return path, archive, original, probe[2], capture


def test_compound_failure_appends_terminal_cause_without_rewriting_read(compound_slot):
    path, archive, original, selected, _ = compound_slot
    payload = path.read_bytes()
    assert payload.startswith(original)
    companion = json.loads(payload[len(original) :])
    assert companion["kind"] == "terminal_after_read"
    assert (
        companion["rollout_read"]["tick"] == 2 and companion["rollout_read"]["episode_index"] == 1
    )
    assert companion["release_error"] == "ConnectionError: fixture torque readback unavailable"
    assert companion["release_confirmed"] is False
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
    legacy_rows = [json.loads(line) for line in payload.splitlines()]
    legacy_rows[-1].pop("release_confirmed")
    assert len(observation_rows(legacy_rows)) == 3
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
    path, _, _, _, _ = compound_slot
    slot = {"order": 1, "bundle": "A", "ic_id": "test", "alias": "test"}
    (tmp_path / "calibration").mkdir()
    (tmp_path / "calibration/manifest.json").write_text("{}")
    shutil.copytree(REPO / "configs/gates", tmp_path / "configs/gates")
    record = rollout_record(tmp_path, slot, "0" * 64, "session", "", 4, path)
    assert record["timing_observations"][-1]["terminal_state_evidence"] == "no_transition_source"
    assert record["timing"]["ticks"] == 3
    assert record["timing"]["rollout_journal"]["raw_lines"] == 4
    assert record["hold_flags"] == ["READ_FAIL", "TORQUE_OFF_E_STOP_ACTIVE"]
    assert timing_failures(record, path.read_bytes()) == []


def test_returned_launcher_uses_worker_horizon_for_last_estop(compound_slot, tmp_path):
    path, _, _, _, capture = compound_slot
    transitions = tmp_path / "transitions"
    transitions.mkdir()
    edge_bytes = (tmp_path / "transitions.jsonl").read_bytes()
    (transitions / path.name).write_bytes(edge_bytes)
    slot = {"order": 1, "bundle": "A", "ic_id": "test", "alias": "test"}
    (tmp_path / "calibration").mkdir()
    (tmp_path / "calibration/manifest.json").write_text("{}")
    shutil.copytree(REPO / "configs/gates", tmp_path / "configs/gates")
    capture = capture | {"path": f"transitions/{path.name}"}
    record = rollout_record(
        tmp_path, slot, "0" * 64, "session", "", 4, path, transition_capture=capture
    )
    assert record["timing_observations"][-1]["terminal_state_evidence"] == "verified"
    assert timing_failures(record, path.read_bytes(), edge_bytes) == []
    record.pop("transitions_observed_through_ns")
    assert timing_failures(record, path.read_bytes(), edge_bytes)
    # Historical launchers had no worker horizon or state-coverage label.
    record["timing_observations"][-1].pop("terminal_state_evidence")
    assert timing_failures(record, path.read_bytes(), edge_bytes) == []


@pytest.mark.parametrize("role", ["preexisting", "unavailable", "observed", "wrong_digest"])
def test_launcher_uses_receipt_admission_before_reading_transition_path(
    compound_slot, tmp_path, role
):
    from kedalion.bringup.slot_custody import read_transition_capture

    path, _, _, _, _ = compound_slot
    transitions = tmp_path / "transitions" / path.name
    transitions.parent.mkdir()
    edge_bytes = (tmp_path / "transitions.jsonl").read_bytes()
    transitions.write_bytes(
        edge_bytes if role in ("observed", "wrong_digest") else b"unadmitted bytes"
    )
    status = "observed" if role == "wrong_digest" else role
    item = {"path": f"transitions/{path.name}", "status": status}
    if status == "observed":
        item.update(
            bytes=len(edge_bytes), sha256=sha256_hex(edge_bytes) if role == "observed" else "0" * 64
        )
    receipt = canonical_json_line({"artifacts": {"transitions": item}})
    (tmp_path / "slot_001.execution.json").write_bytes(receipt)
    capture = read_transition_capture(tmp_path / "slot_001.attempt.json", 1, sha256_hex(receipt))
    assert capture == item
    (tmp_path / "calibration").mkdir()
    (tmp_path / "calibration/manifest.json").write_text("{}")
    shutil.copytree(REPO / "configs/gates", tmp_path / "configs/gates")
    slot = {"order": 1, "bundle": "A", "ic_id": "test", "alias": "test"}
    if role == "wrong_digest":
        with pytest.raises(ValueError, match="worker transition capture"):
            rollout_record(
                tmp_path, slot, "0" * 64, "session", "", 4, path, transition_capture=capture
            )
        return
    record = rollout_record(
        tmp_path, slot, "0" * 64, "session", "", 4, path, transition_capture=capture
    )
    source = edge_bytes if role == "observed" else None
    assert record["transitions_sha256"] == (sha256_hex(source) if source else None)
    assert record["timing_observations"][-1]["terminal_state_evidence"] == (
        "insufficient_transition_coverage" if source else "no_transition_source"
    )
    assert timing_failures(record, path.read_bytes(), source) == []


def test_reader_rejects_false_terminal_companions(compound_slot):
    path, _, _, _, _ = compound_slot
    for mutate in (
        lambda c: c["rollout_read"].update(episode_index=2),
        lambda c: c["rollout_read"].update(tick=1),
        lambda c: c.update(t_send_end=123),
        lambda c: c.update(a_clamped={"left_shoulder_pan.pos": 2.0}),
        lambda c: c.update(flags=["TORQUE_OFF_E_STOP_ACTIVE"]),
        lambda c: c.update(t_terminal_ns=0),
        lambda c: c.update(release_error=""),
        lambda c: c.update(release_confirmed=True),
        lambda c: c.update(release_error=None),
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


@pytest.mark.parametrize(
    "change",
    [
        "honest",
        "proposal",
        "revision",
        "delivery",
        "marks",
        "request",
        "prefix",
        "completion",
        "covered",
        "legacy_coverage",
        "writer_failed_after_flush",
        "timing_removed_release",
        "timing_confirmed_release",
        "wrong_state",
        "late",
        "truncated",
    ],
)
def test_portable_compound_attempt(compound_slot, tmp_path, change):
    from kedalion.bringup import execution_bundle as eb
    from tests.unit.bringup.test_execution_bundle import attempt, rebind

    path, archive, _, _, capture = compound_slot
    root = tmp_path / "attempt"
    evidence, session_dir, paths = attempt(root)
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    for row in rows:
        row.get("rollout_read", row)["episode_index"] = 2
    terminal = rows[-1]
    ref = terminal["rollout_read"]
    if change == "writer_failed_after_flush":
        terminal["release_confirmed"] = True
        terminal["release_error"] = None
        terminal["flags"].remove("TORQUE_RELEASE_UNCONFIRMED")
    if change == "proposal":
        terminal["selected_proposal"][next(iter(terminal["selected_proposal"]))] += 1
    elif change == "revision":
        ref["policy_chunk_seq"] += 1
    elif change == "delivery":
        ref["chunk_arrived"] = not ref["chunk_arrived"]
    elif change == "marks":
        terminal["rollout_read"] = {k: ref[k] for k in ("phase", "episode_index", "tick")}
    elif change == "request":
        ref.update(refill_attempted=False, refill_requested=True)
    elif change == "wrong_state":
        terminal["flags"] = ["TORQUE_OFF_PARKED", "TORQUE_RELEASE_UNCONFIRMED"]
    elif change == "prefix":
        rows[1]["a_raw"] = {}
    transitions = None
    if change in ("covered", "legacy_coverage", "wrong_state", "late", "truncated"):
        log = paths["transitions"]
        log.parent.mkdir(exist_ok=True)
        transitions = (tmp_path / "transitions.jsonl").read_bytes()
        # The native producer's final record is the e-stop itself. The callback returned later.
        last = json.loads(transitions.splitlines()[-1])
        assert last["to"] == "E_STOP_ACTIVE"
        assert last["t_mono_ns"] < terminal["t_terminal_ns"] < capture["observed_through_ns"]
        if change == "late":
            terminal["t_terminal_ns"] = 10**18
        if change == "truncated":
            transitions = b"".join(transitions.splitlines(keepends=True)[:-1])
        log.write_bytes(transitions)
        receipt_file = evidence / "logs/slot_007.execution.json"
        receipt = json.loads(receipt_file.read_bytes())
        if change == "legacy_coverage":
            capture.pop("observed_through_ns")
        receipt["artifacts"]["transitions"].update(capture)
        receipt_file.write_bytes(canonical_json_line(receipt))
        rebind(evidence, "transitions", transitions)
        from kedalion.bringup.eval_bundle import _journal_observations

        if change in ("covered", "legacy_coverage"):
            _journal_observations(
                rows, transitions, "rollout_000002.jsonl", capture.get("observed_through_ns")
            )
        else:
            with pytest.raises(ValueError, match="transition"):
                _journal_observations(
                    rows, transitions, "rollout_000002.jsonl", capture.get("observed_through_ns")
                )
    raw = b"".join(map(canonical_json_line, rows))
    paths["rollout"].write_bytes(raw)
    rebind(evidence, "rollout", raw)
    header, *body = archive.read_bytes().splitlines(keepends=True)
    header = json.loads(header)
    header.update(episode_index=2, sidecar_sha256=sha256_hex(raw))
    if change == "writer_failed_after_flush":
        final = json.loads(body[-1])
        final.update(terminal_writer_failed=True, failed_read_refill=ref["refill_requested"])
        body[-1] = canonical_json_line(final)
        header["body_sha256"] = sha256_hex(b"".join(body))
    if change == "completion":
        header.update(slot_end="duration_elapsed", planned_ticks=3)
    chunks = canonical_json_line(header) + b"".join(body)
    paths["chunks"].write_bytes(chunks)
    rebind(evidence, "chunks", chunks)
    launcher = evidence / "rollouts/slot_007.json"
    launcher_row = json.loads(launcher.read_bytes()) | {"sidecar_sha256": sha256_hex(raw)}
    if transitions is not None:
        launcher_row.update(
            transitions=paths["transitions"].name,
            transitions_sha256=sha256_hex(transitions),
            **(
                {"transitions_observed_through_ns": capture["observed_through_ns"]}
                if "observed_through_ns" in capture
                else {}
            ),
        )
    if change in ("covered", "timing_removed_release", "timing_confirmed_release"):
        from kedalion.bringup import rollout_journal
        from kedalion.bringup.eval_bundle import _journal_observations, rollout_timing

        observations, _ = _journal_observations(
            rows,
            transitions,
            paths["rollout"].name,
            launcher_row.get("transitions_observed_through_ns"),
        )
        if change == "timing_removed_release":
            observations[-1].pop(rollout_journal.TERMINAL_MARK)
        elif change == "timing_confirmed_release":
            observations[-1][rollout_journal.TERMINAL_MARK] = "release_confirmed"
        launcher_row.update(
            timing_source=rollout_journal.SOURCE,
            timing_observations=observations,
            timing=rollout_timing(observations)
            | {"rollout_journal": rollout_journal.journal_counts(observations)},
        )
    launcher.write_bytes(canonical_json_line(launcher_row))
    dest = tmp_path / "portable"
    pin = eb.export_attempt(evidence, 7, session_dir.parent, dest)
    if change == "writer_failed_after_flush":
        report = eb.verify_attempt(dest, pin)
        assert report["status"] == "partial"
        assert report["reconstructed_ticks"] == 2
        assert report["chunk_replay"]["release_confirmed"] is None
        assert report["chunk_replay"]["state_evidence"] is None
        assert "failed_read_release" not in report
        assert "terminal_state_evidence" not in report
        return
    if change not in ("honest", "covered", "legacy_coverage"):
        with pytest.raises(ValueError):
            eb.verify_attempt(dest, pin)
        return
    report = eb.verify_attempt(dest, pin)
    assert report["failed_read_release"] == {
        "confirmed_callbacks": 0,
        "failed_callbacks": 1,
        "final_read_outcome": "release_failed",
    }
    assert report["reconstructed_ticks"] == 2
    assert report["chunk_replay"] == {
        "status": "interrupted",
        "interrupted_tick": 2,
        ("terminal_state" if change == "covered" else "reported_terminal_state"): "E_STOP_ACTIVE",
        "state_evidence": {
            "covered": "verified",
            "legacy_coverage": "insufficient_transition_coverage",
        }.get(change, "no_transition_source"),
        "release_error": terminal["release_error"],
        "release_confirmed": False,
        "goal_written": False,
    }


def test_release_callback_return_records_affirmative_companion(
    tmp_path, fake_bimanual, policy_fakes
):
    path = tmp_path / "sidecar/rollout_000001.jsonl"
    side = SidecarRobot(fake_bimanual, 30, 30, [])
    side.open_sidecar(path, "rollout", 1)
    cut = False
    calls = []
    robot, _, link, feed = session(
        tmp_path, side, policy_fakes, release=calls.append, estop_open=lambda: cut
    )
    side._clock = link.clock
    feed.step(robot, probe=chunk([0.1] * 25))
    link.clock.tick()
    cut = True
    fake_bimanual.obs_error = TimeoutError("fixture observation failed")
    feed.step(robot)
    link.clock.tick()
    feed.step(robot)
    side.close_sidecar()
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    assert len(calls) == 1 and robot.torque_released
    companions = [r for r in rows if r.get("kind") == "terminal_after_read"]
    assert len(companions) == 1
    assert companions[0]["release_confirmed"] is True
    assert companions[0]["release_error"] is None
    archive = tmp_path / "chunks.jsonl"
    feed.write_chunk_log(
        archive, 1, slot_end="supervisor_stopped", planned_ticks=20, sidecar_path=path
    )
    assert len(verify_chunk_log(archive, path)) == 3
    from kedalion.bringup.rollout_journal import failed_read_release, normalize

    periods, journal = normalize(rows, None)
    assert failed_read_release(periods, journal) == {
        "confirmed_callbacks": 1,
        "failed_callbacks": 0,
        "final_read_outcome": "unobserved",
    }
    assert journal["terminal_release_confirmations"] == 1
    assert "terminal_release_failures" not in journal


@pytest.mark.parametrize("skew", [False, True])
def test_returned_attempt_with_production_clocks_and_consumed_validation_failure(
    evaluation_root,  # noqa: F811
    fake_bimanual,
    policy_fakes,
    monkeypatch,
    skew,
):
    from kedalion.bringup import eval_cli, execution_bundle, slot_custody
    from tests.unit.bringup.test_eval_bundle import CKPT, CKPT_PATH, schedule, slot_args

    root = evaluation_root
    evidence, _ = schedule(root, "evaluation", [{"path": CKPT_PATH, "sha256": CKPT}], 30)
    folder = root / "sessions/sess-1"
    args = slot_args(root, evidence, 0, folder)
    calls = []

    def launch(command, log):
        calls.append(command)
        armed = log.with_suffix(".armed.json")
        paths = {role: folder / name for role, name in slot_custody.role_paths(0).items()}

        def publish(side, supervisor, archive, transitions):
            paths["transitions"].parent.mkdir()
            transitions.rename(paths["transitions"])
            archive.rename(paths["chunks"])
            slot_custody.publish_worker(
                armed,
                armed.read_bytes(),
                folder,
                0,
                side,
                sha256_hex(paths["chunks"].read_bytes()),
                supervisor,
            )

        _capture_compound(
            folder,
            fake_bimanual,
            policy_fakes,
            monkeypatch,
            TimeoutError,
            production_clocks=True,
            episode=0,
            publish=publish,
            skew=skew,
        )
        shutil.copy(root / "provenance_fixture.json", folder / "provenance.json")
        return 4

    assert eval_cli.run_slot(args, launch) == (2 if skew else 4)
    dest = root / "portable"
    pin = execution_bundle.export_attempt(evidence, 0, folder.parent, dest)
    assert (dest / "sidecar/rollout_000000.jsonl").is_file()
    assert (dest / "transitions/rollout_000000.jsonl").is_file()
    attempt = json.loads((dest / "attempt.json").read_bytes())
    assert attempt["exit_code"] == 4 and attempt["execution_receipt_sha256"]
    if skew:
        assert (attempt["status"], attempt["stage"]) == ("EVIDENCE_INVALID", "rollout_validation")
        assert not (dest / "launcher.json").exists()
        assert eval_cli.run_slot(args, launch) == 2 and len(calls) == 1
        with pytest.raises(ValueError, match="outside transition coverage"):
            execution_bundle.verify_attempt(dest, pin)
    else:
        report = execution_bundle.verify_attempt(dest, pin)
        assert report["chunk_replay"]["state_evidence"] == "verified"
        assert report["chunk_replay"]["release_confirmed"] is False
        assert report["status"] == "partial"


@pytest.mark.parametrize("persistent", [False, True], ids=["transient", "persistent"])
def test_buffered_terminal_write_retains_checked_prefix_in_sealed_bundle(
    evaluation_root,  # noqa: F811
    fake_bimanual,
    policy_fakes,
    monkeypatch,
    persistent,
):
    import errno
    import io
    from functools import partial

    from kedalion.bringup import execution_bundle, slot_custody
    from kedalion.safety.machine import SupervisorMachine
    from tests.unit.bringup import test_policy_feed
    from tests.unit.bringup.test_eval_bundle import (
        THRESHOLDS,
        evaluated_blocks,
        fake_rollout,
        frozen_spec,
        write_eval_bundle,
    )

    def mixed_launch(folder):
        def launch(command, log):
            if log.name != "slot_000.log" or "aa-1" not in log.parts:
                return fake_rollout(folder)(command, log)
            armed = log.with_suffix(".armed.json")
            paths = {k: folder / v for k, v in slot_custody.role_paths(0).items()}
            side = SidecarRobot(fake_bimanual, 30, 30, [])
            side._clock = lambda: 0
            monkeypatch.setattr(
                test_policy_feed,
                "SupervisorMachine",
                partial(SupervisorMachine, mono_ns=side.capture_time_ns),
            )
            path = paths["rollout"]
            faults = []

            class FaultyRaw(io.FileIO):
                def write(self, data):
                    if b'"release_confirmed"' in bytes(data) and (persistent or not faults):
                        faults.append(1)
                        raise OSError(errno.ENOSPC, "synthetic full writer")
                    return super().write(data)

            # Keep the production BufferedWriter; only the raw syscall boundary faults.
            side.open_sidecar(path, "rollout", 0)
            side._file.close()
            side._file = io.BufferedWriter(FaultyRaw(path, "ab"))
            cut = False
            robot, supervisor, link, feed = session(
                folder, side, policy_fakes, release=lambda _: None, estop_open=lambda: cut
            )
            side._clock = link.clock
            test_policy_feed.run(feed, robot, 2)
            cut = True
            with pytest.raises(OSError, match="synthetic full writer"):
                feed.step(robot)
            if persistent:
                with pytest.raises(OSError, match="synthetic full writer"):
                    side.close_sidecar()
            else:
                side.close_sidecar()
            assert len(faults) >= (2 if persistent else 1)
            assert len(path.read_bytes().splitlines()) == (2 if persistent else 3)
            pin = feed.write_chunk_log(
                paths["chunks"], 0, slot_end="interrupted", planned_ticks=20, sidecar_path=path
            )
            paths["transitions"].parent.mkdir()
            (folder / "transitions.jsonl").rename(paths["transitions"])
            slot_custody.publish_worker(armed, armed.read_bytes(), folder, 0, side, pin, supervisor)
            shutil.copy(evaluation_root / "provenance_fixture.json", folder / "provenance.json")
            return 1

        return launch

    blocks, ics = evaluated_blocks(evaluation_root, rollout=mixed_launch, aa_exit_codes={0: 1})
    evidence = blocks["aa_evidence_dir"]
    sessions = evaluation_root / "sessions"
    portable = evaluation_root / "export"
    pin = execution_bundle.export_attempt(evidence, 0, sessions, portable)
    assert execution_bundle.main(["verify-attempt", str(portable), pin]) == 2
    report = execution_bundle.verify_attempt(portable, pin)
    assert report["reconstructed_ticks"] == 2
    assert report["chunk_replay"]["terminal_writer_failed"]
    bundle = evaluation_root / "sealed"
    write_eval_bundle(
        bundle,
        session_id="stage-a-1",
        spec_path=frozen_spec(evaluation_root, ics),
        thresholds=THRESHOLDS,
        sessions_dir=sessions,
        **blocks,
    )
    sealed = execution_bundle.verify_execution_bundle(bundle)
    row = next(r for r in sealed["slots"] if (r["block"], r["slot"]) == ("aa", 0))
    assert (row["status"], row["reconstructed_ticks"]) == ("partial", 2)
