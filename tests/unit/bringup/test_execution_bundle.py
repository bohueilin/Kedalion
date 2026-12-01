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
