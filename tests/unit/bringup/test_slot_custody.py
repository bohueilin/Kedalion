"""A custody pin must identify the bytes actually produced on this launch attempt."""

import json
from pathlib import Path

import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from tests.unit.bringup.test_eval_bundle import root as evaluation_root  # noqa: F401


def worker(root, *, orphan=False, fallback=False, partial=False):
    from kedalion.bringup import slot_custody as custody
    from kedalion.sim.feed_fault_bench import make_session

    source = Path(__file__).resolve().parents[3]
    session = root / "sessions/sess-1"
    paths = {k: session / v for k, v in custody.role_paths(2).items()}
    paths["rollout"].parent.mkdir(parents=True)
    if orphan:
        paths["park"].write_bytes(b"previous worker")
    token = custody.reserve(session, paths["rollout"])
    evidence = root / "evidence"
    logs = evidence / "logs"
    logs.mkdir(parents=True)
    armed_path = logs / "slot_007.armed.json"
    armed = {
        "slot": 7,
        "session_id": "sess-1",
        "execution_custody": token,
        "scope": {
            "ic_id": "IC",
            "checkpoint_digest": "c" * 64,
            "supervising_human": "Test operator",
            "task": "fixture",
        },
    }
    armed_bytes = canonical_json_line(armed)
    armed_path.write_bytes(armed_bytes)
    rig = make_session(source, "control", 1)
    rig.side.open_sidecar(paths["rollout"], "rollout", 2)
    for _ in range(3):
        rig.feed.step(rig.robot)
        rig.clock.advance()
    rig.side.close_sidecar()
    if not orphan:
        cleanup = paths["shutdown" if fallback else "park"]
        rig.side.open_sidecar(cleanup, "shutdown", None)
        if not fallback:
            rig.side.get_observation()
            rig.side.send_action(rig.follower.positions)
        rig.side.close_sidecar()
    if partial:
        chunks_digest = None
    else:
        chunks_digest = rig.feed.write_chunk_log(
            paths["chunks"],
            2,
            slot_end="duration_elapsed",
            planned_ticks=3,
            sidecar_path=paths["rollout"],
        )
    custody.publish_worker(
        armed_path, armed_bytes, session, 2, rig.side, chunks_digest, rig.supervisor
    )
    return evidence, session, paths, token


@pytest.mark.parametrize(
    "orphan,fallback,partial", [(False, False, False), (True, False, False), (False, True, True)]
)
def test_worker_custody_distinguishes_written_empty_missing_and_preexisting_files(
    tmp_path, orphan, fallback, partial
):
    from kedalion.bringup import slot_custody as custody

    folder, session, paths, token = worker(
        tmp_path, orphan=orphan, fallback=fallback, partial=partial
    )
    receipt = json.loads((folder / "logs/slot_007.execution.json").read_bytes())
    assert receipt["custody_id"] == token["custody_id"]
    assert (receipt["slot"], receipt["episode_index"], receipt["session_id"]) == (
        7,
        2,
        session.name,
    )
    roles = receipt["artifacts"]
    assert roles["rollout"]["sha256"] == sha256_hex(paths["rollout"].read_bytes())
    assert roles["chunks"]["status"] == ("unavailable" if partial else "observed")
    assert roles["park"]["status"] == (
        "preexisting" if orphan else "unavailable" if fallback else "observed"
    )
    if fallback:
        assert roles["shutdown"]["status"] == "observed" and roles["shutdown"]["bytes"] == 0
    elif orphan:
        assert "sha256" not in roles["park"]
    assert custody.receipt_pin(
        folder / "logs/slot_007.attempt.json", token, session.name, 7
    ) == sha256_hex((folder / "logs/slot_007.execution.json").read_bytes())


def test_swapped_worker_receipt_is_unavailable_for_a_different_attempt(tmp_path):
    from kedalion.bringup import slot_custody as custody

    folder, session, _, token = worker(tmp_path)
    attempt = folder / "logs/slot_007.attempt.json"
    assert custody.receipt_pin(attempt, token | {"custody_id": "f" * 32}, session.name, 7) is None
    assert custody.receipt_pin(attempt, token, "another-session", 7) is None


@pytest.mark.parametrize("interrupted", [True, False])
def test_launcher_resolves_attempt_custody_even_when_no_worker_receipt(
    evaluation_root,  # noqa: F811 -- imported fixture
    interrupted,
):
    from kedalion.bringup import eval_cli
    from tests.unit.bringup.test_eval_bundle import (
        CKPT,
        CKPT_PATH,
        fake_rollout,
        schedule,
        slot_args,
    )

    folder, _ = schedule(evaluation_root, "custody", [{"path": CKPT_PATH, "sha256": CKPT}], 30)
    session = evaluation_root / "sessions/sess-1"
    args = slot_args(evaluation_root, folder, 0, session)
    if interrupted:

        def failed(command, log):
            raise KeyboardInterrupt()

        with pytest.raises(KeyboardInterrupt):
            eval_cli.run_slot(args, failed)
    else:
        assert eval_cli.run_slot(args, fake_rollout(session)) == 0
    attempt = json.loads((folder / "logs/slot_000.attempt.json").read_bytes())
    assert attempt["status"] == ("INTERRUPTED" if interrupted else "RETURNED")
    assert attempt["execution_custody"]["episode_index"] == 0
    assert attempt["execution_receipt_sha256"] is None


@pytest.mark.parametrize("name", ["../outside", "/outside", "nested/../../outside"])
def test_fence_rejects_absolute_or_parent_traversal(tmp_path, name):
    from kedalion.bringup.slot_custody import _fenced

    with pytest.raises(ValueError):
        _fenced(tmp_path, name)


def test_trusted_parent_alias_retains_only_the_closed_writer_inode(tmp_path):
    from kedalion.bringup import slot_custody as custody
    from kedalion.sim.feed_fault_bench import make_session

    base = tmp_path / "actual"
    base.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(base, target_is_directory=True)
    _, _, paths, _ = worker(alias)
    receipt = json.loads((base / "evidence/logs/slot_007.execution.json").read_bytes())
    assert receipt["artifacts"]["rollout"]["status"] == "observed"
    assert receipt["artifacts"]["park"]["status"] == "observed"

    rig = make_session(Path(__file__).resolve().parents[3], "control", 1)
    role = paths["shutdown"]
    rig.side.open_sidecar(role, "shutdown", None)
    rig.side.close_sidecar()
    old = role.with_name("original")
    role.rename(old)
    role.write_bytes(b"")
    assert not rig.side.closed_sidecar_matches(role, role.stat())
    role.unlink()
    role.symlink_to(old)
    with pytest.raises(ValueError):
        custody._fenced(base / "sessions/sess-1", "sidecar/shutdown_000002.jsonl")
