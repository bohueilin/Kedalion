"""Offline freeze publication, independent verification and declared session chronology."""

import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from kedalion.evidence.canonical import canonical_json_line
from kedalion.sim import replay_prereg_freeze as publication
from kedalion.sim.replay_prereg import main


@pytest.fixture
def paths(tmp_path, residual_draft, monkeypatch):
    source = tmp_path / "checkout"
    source.mkdir()

    def git(*args):
        return subprocess.check_output(["git", "-C", str(source), *args], text=True).strip()

    git("init", "--quiet")
    git(
        "-c",
        "user.name=Example",
        "-c",
        "user.email=test@example.org",
        "commit",
        "--allow-empty",
        "--no-gpg-sign",
        "-qm",
        "test checkout",
    )
    monkeypatch.setattr(publication, "SOURCE_ROOT", source)
    monkeypatch.chdir(tmp_path)
    draft, receipt = tmp_path / "draft.json", tmp_path / "frozen.json"
    draft.write_text(json.dumps(residual_draft))
    return draft, receipt, git("rev-parse", "HEAD")


def freeze(paths):
    draft, receipt, _ = paths
    return main(["freeze", str(draft), str(receipt)])


def check(receipt, digest, *starts):
    args = ["check", str(receipt), "--sha256", digest]
    for start in starts:
        args.extend(["--session-start", start])
    return main(args)


def sha(receipt):
    return hashlib.sha256(receipt.read_bytes()).hexdigest()


def test_cli_publishes_complete_canonical_receipt_and_checks_copy(paths, capsys, monkeypatch):
    draft, receipt, commit = paths
    monkeypatch.setenv("GIT_DIR", str(receipt.parent / "missing"))
    assert freeze(paths) == 0
    digest = sha(receipt)
    assert digest in capsys.readouterr().out
    record = json.loads(receipt.read_bytes())
    assert receipt.read_bytes() == canonical_json_line(record)
    assert record["source_commit"] == commit
    assert record["spec"]["spec_id"] == json.loads(draft.read_bytes())["spec_id"]
    original = receipt.read_bytes()
    assert freeze(paths) == 0
    assert receipt.read_bytes() == original
    moved = receipt.with_name("copy.json")
    moved.write_bytes(original)
    monkeypatch.setattr(publication, "SOURCE_ROOT", moved.parent / "unavailable")
    assert check(moved, digest) == 0
    assert "chronology unchecked" in capsys.readouterr().out.lower()
    assert check(moved, "0" * 64) == 2
    assert check(moved, "truncated") == 2


def test_start_chronology_requires_all_declared_sessions_once(paths):
    _, receipt, _ = paths
    assert freeze(paths) == 0
    digest = sha(receipt)
    stamp = json.loads(receipt.read_bytes())["frozen_at_utc"]
    moment = datetime.fromisoformat(stamp)

    def shift(delta):
        return (moment + timedelta(microseconds=delta)).isoformat().replace("+00:00", "Z")

    dev, held = f"s-dev={shift(1)}", f"s-held={shift(2)}"
    assert check(receipt, digest, held, dev) == 0
    for starts in [
        (dev,),
        (dev, dev),
        (held, dev, dev),
        (dev, held, f"extra={stamp}"),
        (dev, f"s-held={stamp}"),
        (held, f"s-dev={shift(-1)}"),
        (dev, "s-held=2030-02-30T12:00:00Z"),
        (dev, "s-held"),
    ]:
        assert check(receipt, digest, *starts) == 2


@pytest.mark.parametrize("change", ["utc", "source", "invalid_spec", "format", "duplicate"])
def test_edited_receipt_refuses_even_with_self_recomputed_digest(paths, change):
    _, receipt, _ = paths
    assert freeze(paths) == 0
    record = json.loads(receipt.read_bytes())
    if change == "utc":
        record["frozen_at_utc"] = "2026-02-30T00:00:00Z"
    if change == "source":
        record["source_commit"] = "HEAD"
    if change == "invalid_spec":
        del record["spec"]["spec_id"]
    data = canonical_json_line(record)
    if change == "format":
        data = data.rstrip()
    if change == "duplicate":
        data = b'{"source_commit":"a",' + data[1:]
    receipt.write_bytes(data)
    assert check(receipt, sha(receipt)) == 2


def test_refreeze_different_draft_preserves_original(paths, residual_draft):
    draft, receipt, _ = paths
    assert freeze(paths) == 0
    original = receipt.read_bytes()
    draft.write_text(json.dumps({**residual_draft, "spec_id": "different-spec"}))
    assert freeze(paths) == 2
    assert receipt.read_bytes() == original


def test_concurrent_publications_return_one_complete_receipt(paths):
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(freeze, [paths] * 4)) == [0] * 4
    _, receipt, _ = paths
    assert check(receipt, sha(receipt)) == 0


def test_failed_publication_leaves_no_receipt(paths, monkeypatch):
    def fail_link(self, target):
        raise OSError("injected publication failure")

    monkeypatch.setattr(Path, "hardlink_to", fail_link)
    assert freeze(paths) == 2
    assert not paths[1].exists()
    assert sorted(p.name for p in paths[1].parent.iterdir()) == ["checkout", "draft.json"]


def test_valid_looking_time_and_commit_edits_fail_independent_digest(paths):
    _, receipt, _ = paths
    assert freeze(paths) == 0
    digest = sha(receipt)
    row = json.loads(receipt.read_bytes())
    for change in [{"frozen_at_utc": "2000-01-01T00:00:00Z"}, {"source_commit": "f" * 40}]:
        receipt.write_bytes(canonical_json_line(row | change))
        assert check(receipt, digest) == 2


def test_uncommitted_source_cannot_claim_preregistration_provenance(paths, capsys):
    code = publication.SOURCE_ROOT / "src" / "kedalion"
    code.mkdir(parents=True)
    (code / "extra.py").write_text("# local edit")
    assert freeze(paths) == 2
    assert "uncommitted" in capsys.readouterr().err
    assert not paths[1].exists()


@pytest.mark.parametrize(
    ("changes", "accepted"),
    [
        ({"recording_mode": "SHADOW", "register_profile": "AUTONOMOUS"}, False),
        ({"recording_mode": "AUTONOMOUS_SUPERVISED", "register_profile": "TELEOP"}, False),
        ({"recording_mode": "SHADOW", "register_profile": "TELEOP"}, True),
        ({"recording_mode": "AUTONOMOUS_SUPERVISED", "register_profile": "AUTONOMOUS"}, True),
        ({"alignment_rule": "TODO"}, False),
        ({"decision_owner": "not selected"}, False),
        ({"spec_id": "tbd"}, False),
    ],
)
def test_freeze_requires_resolved_owner_choices_and_consistent_profile(paths, changes, accepted):
    draft, receipt, _ = paths
    draft.write_text(json.dumps(json.loads(draft.read_bytes()) | changes))
    assert freeze(paths) == (0 if accepted else 2)
    assert receipt.exists() == accepted
