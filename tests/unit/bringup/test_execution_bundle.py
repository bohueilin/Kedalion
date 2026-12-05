"""Portable execution custody is verifiable without the source sessions or grading inputs."""

import shutil

import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from tests.unit.bringup.test_eval_bundle import root as evaluation_root  # noqa: F401
from tests.unit.bringup.test_slot_custody import worker


def attempt(root, *, interrupted=False, orphan=False):
    evidence, session, paths, token = worker(
        root, fallback=interrupted, partial=interrupted, orphan=orphan
    )
    receipt = evidence / "logs/slot_007.execution.json"
    pin = sha256_hex(receipt.read_bytes())
    info = dict(
        slot=7,
        session_id=session.name,
        execution_custody=token,
        execution_receipt_sha256=pin,
        alias="A",
        ic_id="IC",
        supervising_human="Test operator",
        **({"error": "KeyboardInterrupt"} if interrupted else {"exit_code": 0}),
        status="INTERRUPTED" if interrupted else "RETURNED",
    )
    (evidence / "logs/slot_007.attempt.json").write_bytes(canonical_json_line(info))
    if not interrupted:
        (evidence / "rollouts").mkdir()
        (evidence / "rollouts/slot_007.json").write_bytes(
            canonical_json_line(
                dict(
                    order=7,
                    session_id=session.name,
                    sidecar=paths["rollout"].name,
                    sidecar_sha256=sha256_hex(paths["rollout"].read_bytes()),
                    transitions=None,
                    transitions_sha256=None,
                    exit_code=0,
                    checkpoint_sha256="c" * 64,
                    alias="A",
                    ic_id="IC",
                    execution_receipt_sha256=pin,
                )
            )
        )
    return evidence, session, paths


@pytest.mark.parametrize("interrupted,orphan", [(False, False), (True, False), (False, True)])
def test_export_replays_after_source_deletion(tmp_path, interrupted, orphan):
    from kedalion.bringup import execution_bundle as eb

    evidence, session, _ = attempt(tmp_path, interrupted=interrupted, orphan=orphan)
    out = tmp_path / "portable"
    pin = eb.export_attempt(evidence, 7, session.parent, out)
    shutil.rmtree(evidence)
    shutil.rmtree(session)
    report = eb.verify_attempt(out, pin)
    assert report["attempt_status"] == ("INTERRUPTED" if interrupted else "RETURNED")
    assert report["reconstructed_ticks"] == (None if interrupted else 3)
    assert report["cleanup"]["park"] == (
        "preexisting" if orphan else "unavailable" if interrupted else {"observed_rows": 1}
    )
    if interrupted:
        assert report["cleanup"]["shutdown"] == {"observed_rows": 0}


@pytest.mark.parametrize(
    "mutation", ["swapped_slot", "sidecar", "undeclared", "symlink", "removed", "changed_index"]
)
def test_portable_rejects_foreign_missing_or_changed_bytes(tmp_path, mutation):
    from kedalion.bringup import execution_bundle as eb

    evidence, session, paths = attempt(tmp_path)
    out = tmp_path / "export"
    pin = eb.export_attempt(evidence, 7, session.parent, out)
    file = out / "sidecar/rollout_000002.jsonl"
    if mutation == "sidecar":
        file.write_bytes(b"edited")
    elif mutation == "swapped_slot":
        (out / "attempt.json").write_bytes(b'{"slot":8}')
    elif mutation == "undeclared":
        (out / "sidecar/park_999999.jsonl").write_bytes(b"")
    elif mutation == "symlink":
        file.unlink()
        file.symlink_to(paths["rollout"])
    elif mutation == "removed":
        file.unlink()
    else:
        (out / "index.json").write_bytes(b"{}")
    with pytest.raises((ValueError, OSError)):
        eb.verify_attempt(out, pin)


def test_export_rejects_replaced_source_member_and_symlink_before_publishing(tmp_path):
    from kedalion.bringup import execution_bundle as eb

    evidence, session, paths = attempt(tmp_path)
    out = tmp_path / "export"
    raw = paths["park"].read_bytes()
    paths["park"].write_bytes(b"changed")
    with pytest.raises(ValueError):
        eb.export_attempt(evidence, 7, session.parent, out)
    assert not out.exists()
    foreign = tmp_path / "foreign"
    foreign.write_bytes(raw)
    paths["park"].unlink()
    paths["park"].symlink_to(foreign)
    with pytest.raises(ValueError):
        eb.export_attempt(evidence, 7, session.parent, out)
    assert not out.exists()


def test_supplementary_bundle_verifier_recovers_all_declared_slots_and_legacy_absence(
    evaluation_root,  # noqa: F811 -- imported fixture
):
    from kedalion.bringup import execution_bundle as eb
    from tests.unit.bringup.test_eval_bundle import (
        THRESHOLDS,
        evaluated_blocks,
        frozen_spec,
        write_eval_bundle,
    )

    bundle = evaluation_root / "bundle"
    blocks, ics = evaluated_blocks(evaluation_root)
    write_eval_bundle(
        bundle,
        session_id="report",
        spec_path=frozen_spec(evaluation_root, ics),
        thresholds=THRESHOLDS,
        sessions_dir=evaluation_root / "sessions",
        **blocks,
    )
    report = eb.verify_execution_bundle(bundle)
    assert report["status"] == "partial"
    assert len(report["slots"]) == 70
    assert all(slot["custody"] == "receipt_unavailable" for slot in report["slots"])
    (bundle / "execution/index.json").unlink()
    with pytest.raises((ValueError, OSError)):
        eb.verify_execution_bundle(bundle)
    from kedalion.evidence.bundle import write_manifest, write_sha256sums
    from kedalion.evidence.trace import write_chain

    old = evaluation_root / "old"
    old.mkdir()
    with pytest.raises(ValueError):
        eb.verify_execution_bundle(old)
    write_chain(old / "steps.jsonl", [{"step": "input", "file": "legacy"}])
    write_manifest(old)
    write_sha256sums(old)
    assert eb.verify_execution_bundle(old) == {"status": "legacy", "slots": []}


def rebind(evidence, role, raw, *, path=None):
    """Reseal local metadata so semantic checks, rather than stale byte pins, decide."""
    import json

    receipt_file = evidence / "logs/slot_007.execution.json"
    receipt = json.loads(receipt_file.read_bytes())
    item = receipt["artifacts"][role]
    item.update(bytes=len(raw), sha256=sha256_hex(raw))
    if path is not None:
        item["path"] = path
    receipt_file.write_bytes(canonical_json_line(receipt))
    for file in (evidence / "logs/slot_007.attempt.json", evidence / "rollouts/slot_007.json"):
        if file.exists():
            meta = json.loads(file.read_bytes())
            meta["execution_receipt_sha256"] = sha256_hex(receipt_file.read_bytes())
            file.write_bytes(canonical_json_line(meta))


@pytest.mark.parametrize(
    "change", ["rollout_as_cleanup", "chunk_without_binding", "foreign_role", "different_episode"]
)
def test_rehashed_substitutions_do_not_establish_semantic_replay(tmp_path, change):
    import json

    from kedalion.bringup import execution_bundle as eb

    evidence, session, paths = attempt(tmp_path)
    role = "park" if change in ("rollout_as_cleanup", "foreign_role") else "chunks"
    raw = paths[role].read_bytes()
    if change == "rollout_as_cleanup":
        raw = paths["rollout"].read_bytes()
    if role == "chunks":
        header, *body = raw.splitlines(keepends=True)
        head = json.loads(header)
        if change == "different_episode":
            head["episode_index"] = 3
        else:
            head.pop("sidecar_sha256")
        raw = canonical_json_line(head) + b"".join(body)
    paths[role].write_bytes(raw)
    rebind(evidence, role, raw, path="/foreign" if change == "foreign_role" else None)
    dest = tmp_path / "out"
    with pytest.raises(ValueError):
        pin = eb.export_attempt(evidence, 7, session.parent, dest)
        eb.verify_attempt(dest, pin)


def test_incomplete_interrupted_pair_is_exportable_and_fails_full_tick_replay(tmp_path):
    import json

    from kedalion.bringup import execution_bundle as eb

    evidence, session, paths = attempt(tmp_path)
    # One durable read has no corresponding completed selection when the worker is interrupted.
    raw = paths["rollout"].read_bytes()
    tick = json.loads(raw.splitlines()[-1]) | {"tick": 3}
    raw += canonical_json_line(tick)
    paths["rollout"].write_bytes(raw)
    rebind(evidence, "rollout", raw)
    launcher = evidence / "rollouts/slot_007.json"
    launcher.write_bytes(
        canonical_json_line(json.loads(launcher.read_bytes()) | {"sidecar_sha256": sha256_hex(raw)})
    )
    head, *body = paths["chunks"].read_bytes().splitlines(keepends=True)
    head = json.loads(head) | {
        "sidecar_sha256": sha256_hex(raw),
        "slot_end": "interrupted",
        "planned_ticks": 4,
    }
    chunks = canonical_json_line(head) + b"".join(body)
    paths["chunks"].write_bytes(chunks)
    rebind(evidence, "chunks", chunks)
    dest = tmp_path / "out"
    pin = eb.export_attempt(evidence, 7, session.parent, dest)
    assert (dest / "sidecar/rollout_000002.jsonl").read_bytes() == raw
    with pytest.raises(ValueError, match="incomplete sidecar tick coverage"):
        eb.verify_attempt(dest, pin)


def test_sealed_bundle_replays_bound_slot_after_original_sources_removed(
    evaluation_root,  # noqa: F811 -- imported fixture
):
    import json

    from kedalion.bringup import execution_bundle as eb
    from kedalion.bringup import slot_custody
    from kedalion.sim.feed_fault_bench import make_session
    from tests.unit.bringup.test_eval_bundle import (
        REPO,
        THRESHOLDS,
        evaluated_blocks,
        fake_rollout,
        frozen_spec,
        write_eval_bundle,
    )

    def mixed_launch(session):
        def launch(command, log):
            if log.name != "slot_000.log" or "aa-1" not in log.parts:
                return fake_rollout(session)(command, log)
            armed_file = log.with_suffix(".armed.json")
            armed = armed_file.read_bytes()
            index = json.loads(armed)["execution_custody"]["episode_index"]
            paths = {k: session / v for k, v in slot_custody.role_paths(index).items()}
            rig = make_session(REPO, "control", 2)
            rig.side.open_sidecar(paths["rollout"], "rollout", index)
            for _ in range(3):
                rig.feed.step(rig.robot)
                rig.clock.advance()
            rig.side.close_sidecar()
            rig.side.open_sidecar(paths["park"], "shutdown", None)
            rig.side.close_sidecar()
            pin = rig.feed.write_chunk_log(
                paths["chunks"],
                index,
                slot_end="duration_elapsed",
                planned_ticks=3,
                sidecar_path=paths["rollout"],
            )
            slot_custody.publish_worker(
                armed_file, armed, session, index, rig.side, pin, rig.supervisor
            )
            shutil.copy(evaluation_root / "provenance_fixture.json", session / "provenance.json")
            return 0

        return launch

    blocks, ics = evaluated_blocks(evaluation_root, rollout=mixed_launch)
    bundle = evaluation_root / "bundle"
    spec = frozen_spec(evaluation_root, ics)
    source_park = evaluation_root / "sessions/sess-1/sidecar/park_000000.jsonl"
    source_park.write_bytes(b"changed after worker receipt")
    with pytest.raises(ValueError, match="artifact digest"):
        write_eval_bundle(
            bundle,
            session_id="stage-a-1",
            spec_path=spec,
            thresholds=THRESHOLDS,
            sessions_dir=evaluation_root / "sessions",
            **blocks,
        )
    assert not bundle.exists()
    source_park.write_bytes(b"")
    result = write_eval_bundle(
        bundle,
        session_id="stage-a-1",
        spec_path=spec,
        thresholds=THRESHOLDS,
        sessions_dir=evaluation_root / "sessions",
        **blocks,
    )
    assert result["verdict"] == "PROVEN"
    shutil.rmtree(evaluation_root / "sessions")
    shutil.rmtree(blocks["evidence_dir"])
    shutil.rmtree(blocks["aa_evidence_dir"])
    report = eb.verify_execution_bundle(bundle)
    bound = [row for row in report["slots"] if row["custody"] == "bound"]
    assert len(bound) == 1
    assert (bound[0]["block"], bound[0]["slot"], bound[0]["reconstructed_ticks"]) == ("aa", 0, 3)
    assert bound[0]["cleanup"]["park"] == {"observed_rows": 0}


def test_untrusted_schedule_identity_must_match_portable_launcher_and_attempt(tmp_path):
    from kedalion.bringup import execution_bundle as eb

    evidence, session, _ = attempt(tmp_path)
    out = tmp_path / "out"
    pin = eb.export_attempt(evidence, 7, session.parent, out)
    with pytest.raises(ValueError, match="schedule"):
        eb._verify_group(out, pin, scheduled={"order": 7, "alias": "B", "ic_id": "IC"})


def metadata_for_test(evidence):
    from kedalion.bringup.execution_bundle import _sources

    return {
        name: (evidence / path).read_bytes()
        for name, path in _sources(7).items()
        if (evidence / path).is_file()
    }


@pytest.mark.parametrize(
    "status,change",
    [
        ("RESERVED", {"execution_receipt_sha256": None}),
        ("RESERVED", {"execution_receipt_sha256": "a" * 64}),
        ("RESERVED", {"exit_code": 0}),
        ("RESERVED", {"resolved_at_utc": "now"}),
        ("RETURNED", {}),
        ("RETURNED", {"exit_code": False}),
        ("INTERRUPTED", {}),
        ("INTERRUPTED", {"error": "KeyboardInterrupt", "exit_code": 1}),
    ],
)
def test_impossible_attempt_outcomes_are_rejected(tmp_path, status, change):
    import json

    from kedalion.bringup import execution_bundle as eb

    evidence, _, _ = attempt(tmp_path)
    metadata = metadata_for_test(evidence)
    metadata.pop("launcher.json")
    row = json.loads(metadata["attempt.json"])
    for key in ("error", "exit_code", "execution_receipt_sha256"):
        row.pop(key, None)
    row["status"] = status
    if status != "RESERVED":
        row["execution_receipt_sha256"] = None
    metadata["attempt.json"] = canonical_json_line(row | change)
    with pytest.raises(ValueError):
        eb._identity(metadata, 7)


def test_returned_before_launcher_and_unresolved_reservation_are_readable(tmp_path):
    import json

    from kedalion.bringup import execution_bundle as eb

    evidence, _, _ = attempt(tmp_path)
    metadata = metadata_for_test(evidence)
    metadata.pop("launcher.json")
    eb._identity(metadata, 7)
    row = json.loads(metadata["attempt.json"])
    del row["execution_receipt_sha256"], row["exit_code"]
    metadata["attempt.json"] = canonical_json_line(row | {"status": "RESERVED"})
    metadata.pop("armed.json")
    eb._identity(metadata, 7)


@pytest.mark.parametrize(
    "where,key,value",
    [
        ("scope", "ic_id", "other"),
        ("scope", "checkpoint_digest", "d" * 64),
        ("scope", "supervising_human", "Another operator"),
        ("armed", "scope", {}),
        ("launcher", "exit_code", False),
    ],
)
def test_current_armed_scope_and_typed_launcher_must_match(tmp_path, where, key, value):
    import json

    from kedalion.bringup import execution_bundle as eb

    evidence, _, _ = attempt(tmp_path)
    metadata = metadata_for_test(evidence)
    name = "launcher.json" if where == "launcher" else "armed.json"
    row = json.loads(metadata[name])
    (row["scope"] if where == "scope" else row)[key] = value
    metadata[name] = canonical_json_line(row)
    with pytest.raises(ValueError):
        eb._identity(metadata, 7)


@pytest.mark.parametrize(
    "change",
    [
        "identity_only",
        "negative_read",
        "backwards_read",
        "no_pose_or_error",
        "write_without_times",
        "inverted_send",
    ],
)
def test_rebound_cleanup_rows_require_observed_io(tmp_path, change):
    import json

    from kedalion.bringup import execution_bundle as eb

    evidence, session, paths = attempt(tmp_path)
    row = json.loads(paths["park"].read_bytes())
    if change == "identity_only":
        row = {key: row[key] for key in ("tick", "phase", "episode_index")}
    elif change == "negative_read":
        row["t_bus_read_start"] = -1
    elif change == "backwards_read":
        row["t_bus_read_end"] = row["t_bus_read_start"] - 1
    elif change == "no_pose_or_error":
        row["q_follower"] = None
    elif change == "write_without_times":
        row["t_send_start"] = row["t_send_end"] = None
    else:
        row["t_send_end"] = row["t_send_start"] - 1
    raw = canonical_json_line(row)
    paths["park"].write_bytes(raw)
    rebind(evidence, "park", raw)
    dest = tmp_path / "export"
    pin = eb.export_attempt(evidence, 7, session.parent, dest)
    with pytest.raises(ValueError):
        eb.verify_attempt(dest, pin)


@pytest.mark.parametrize("failed_read", [False, True])
def test_genuine_suppressed_cleanup_read_counts_without_a_write(tmp_path, failed_read):
    import json

    from kedalion.bringup import execution_bundle as eb

    evidence, session, paths = attempt(tmp_path)
    row = json.loads(paths["park"].read_bytes()) | {
        "a_raw": {},
        "a_clamped": {},
        "t_send_start": None,
        "t_send_end": None,
    }
    if failed_read:
        row.update(q_follower=None, read_error="ConnectionError: read failed", flags=["READ_FAIL"])
    else:
        row["flags"] = ["TORQUE_OFF_E_STOP_ACTIVE"]
    raw = canonical_json_line(row)
    paths["park"].write_bytes(raw)
    rebind(evidence, "park", raw)
    dest = tmp_path / "export"
    pin = eb.export_attempt(evidence, 7, session.parent, dest)
    assert eb.verify_attempt(dest, pin)["cleanup"]["park"] == {"observed_rows": 1}


def test_cleanup_timeout_companion_counts_the_source_read_once(tmp_path):
    import json

    from kedalion.bringup import execution_bundle as eb
    from kedalion.evidence.hold_resend import JOINTS

    evidence, session, paths = attempt(tmp_path)
    failed = json.loads(paths["park"].read_bytes())
    failed.update(
        q_follower=None,
        read_error="TimeoutError: camera",
        flags=["READ_FAIL"],
        a_raw={},
        a_clamped={},
        clamped=[],
        t_send_start=None,
        t_send_end=None,
    )
    at = failed["t_bus_read_end"]
    companion = {
        "a_raw": {},
        "a_clamped": dict.fromkeys(JOINTS, 0.0),
        "clamped": [],
        "flags": ["HOLD_FRAME_STALE"],
        "read_retry_count": failed["read_retry_count"],
        "t_send_start": at + 1,
        "t_send_end": at + 2,
    }
    raw = canonical_json_line(failed) + canonical_json_line(companion)
    paths["park"].write_bytes(raw)
    rebind(evidence, "park", raw)
    dest = tmp_path / "export"
    pin = eb.export_attempt(evidence, 7, session.parent, dest)
    assert eb.verify_attempt(dest, pin)["cleanup"]["park"] == {"observed_rows": 1}


def test_historical_no_custody_metadata_remains_readable_without_new_scope_or_outcome_fields(
    tmp_path,
):
    from kedalion.bringup import execution_bundle as eb

    evidence = tmp_path / "evidence"
    (evidence / "logs").mkdir(parents=True)
    (evidence / "rollouts").mkdir()
    base = {"session_id": "legacy", "alias": "A", "ic_id": "IC"}
    (evidence / "logs/slot_007.attempt.json").write_bytes(
        canonical_json_line(base | {"slot": 7, "status": "RETURNED"})
    )
    (evidence / "logs/slot_007.armed.json").write_bytes(
        canonical_json_line({"session_id": "legacy", "slot": 7})
    )
    (evidence / "rollouts/slot_007.json").write_bytes(canonical_json_line(base | {"order": 7}))
    dest = tmp_path / "export"
    pin = eb.export_attempt(evidence, 7, tmp_path / "sessions", dest)
    report = eb.verify_attempt(dest, pin)
    assert (report["custody"], report["status"]) == ("legacy", "partial")
    assert eb.main(["verify-attempt", str(dest), pin]) == 2
    (evidence / "rollouts/slot_007.json").write_bytes(
        canonical_json_line(base | {"order": 7, "transitions_observed_through_ns": 123})
    )
    assert (
        eb.main(["export-attempt", str(evidence), "7", str(tmp_path), str(tmp_path / "bad")]) == 1
    )


@pytest.mark.parametrize("change", ["extra_observation", "removed_observation"])
def test_resealed_launcher_projection_must_equal_retained_source(tmp_path, change):
    import json

    from kedalion.bringup import execution_bundle as eb
    from kedalion.bringup.eval_bundle import rollout_timing, timing_observations

    evidence, session, paths = attempt(tmp_path)
    launcher = evidence / "rollouts/slot_007.json"
    record = json.loads(launcher.read_bytes())
    ticks = [json.loads(line) for line in paths["rollout"].read_bytes().splitlines()]
    observations = timing_observations(ticks)
    if change == "extra_observation":
        observations.append(observations[-1])
    else:
        observations.pop()
    record.update(
        timing_source="OBSERVED",
        timing_observations=observations,
        timing=rollout_timing(observations),
    )
    launcher.write_bytes(canonical_json_line(record))
    out = tmp_path / "export"
    pin = eb.export_attempt(evidence, 7, session.parent, out)
    with pytest.raises(ValueError, match="timing observations differ"):
        eb.verify_attempt(out, pin)


def test_publisher_checks_final_projection_before_creating_destination(
    evaluation_root,  # noqa: F811
    monkeypatch,
):
    from kedalion.bringup import eval_bundle
    from tests.unit.bringup.test_eval_bundle import THRESHOLDS, evaluated_blocks, frozen_spec

    blocks, ics = evaluated_blocks(evaluation_root)
    write = eval_bundle._write_jsonl

    def change_projection(path, rows):
        if path.name == "rollout_timing.jsonl":
            rows = [dict(row) for row in rows]
            rows[0].pop("execution_receipt_sha256")
        write(path, rows)

    monkeypatch.setattr(eval_bundle, "_write_jsonl", change_projection)
    out = evaluation_root / "sealed"
    with pytest.raises(ValueError, match="evaluation/slot_000: bundle timing differs"):
        eval_bundle.write_eval_bundle(
            out,
            session_id="fixture",
            spec_path=frozen_spec(evaluation_root, ics),
            thresholds=THRESHOLDS,
            sessions_dir=evaluation_root / "sessions",
            **blocks,
        )
    assert not out.exists()
    assert not out.with_suffix(".decision.json").exists()
