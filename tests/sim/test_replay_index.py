"""Prepare a D-V input manifest from synthetic recording archives and explicit owner ranges."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from tests.sim.test_replay_study_inputs import Fixture


def owner_choices(fixture):
    return {
        "schema_id": "kedalion.replay-annotations.v1",
        "sessions": {session: {"0": [[0, 2]]} for session in fixture.index["sessions"]},
    }


def cli(fixture, annotations, out, digest=None):
    from kedalion.sim.replay_index import main

    return main(
        [
            "--receipt",
            str(fixture.receipt),
            "--sha256",
            digest or fixture.digest,
            "--sessions-dir",
            str(fixture.directory),
            "--annotations",
            str(annotations),
            "--out",
            str(out),
        ]
    )


@pytest.mark.parametrize("mode", ["TELEOP_RECORD", "SHADOW", "AUTONOMOUS_SUPERVISED"])
def test_hashes_current_archive_and_preserves_explicit_owner_selection(
    tmp_path, residual_draft, mode, capsys
):
    archive = Fixture(tmp_path, residual_draft, mode)
    requested = owner_choices(archive)
    requested["sessions"]["s-dev"]["0"] = []
    choices = tmp_path / "annotations.json"
    choices.write_text(json.dumps(requested))
    expected = archive.index
    expected["sessions"]["s-dev"]["episodes"][0]["free_space_ticks"] = []
    before = {p: p.read_bytes() for p in archive.directory.rglob("*") if p.is_file()}
    assert cli(archive, choices, archive.manifest) == 0
    assert archive.manifest.read_bytes() == canonical_json_line(expected)
    assert sha256_hex(archive.manifest.read_bytes()) in capsys.readouterr().out
    after = {p: p.read_bytes() for p in archive.directory.rglob("*") if p.is_file()}
    assert after == before
    # Every existing destination, including an identical index, is write-once.
    assert cli(archive, choices, archive.manifest) == 2
    assert archive.manifest.read_bytes() == canonical_json_line(expected)


@pytest.mark.parametrize(
    "problem",
    [
        "extra_session",
        "missing_session",
        "missing_episode",
        "unknown_episode",
        "leading_zero",
        "duplicate_key",
        "bad_range",
        "wrong_schema",
        "unknown_field",
        "wrong_digest",
        "source_mismatch",
        "archive_destination",
        "aliased_archive_destination",
        "symlinked_source",
    ],
)
def test_refuses_before_publishing(tmp_path, residual_draft, problem):
    archive = Fixture(tmp_path, residual_draft, "TELEOP_RECORD")
    choices = tmp_path / "annotations.json"
    requested = owner_choices(archive)
    sessions = requested["sessions"]
    out = archive.manifest
    digest = archive.digest
    if problem == "extra_session":
        sessions["s-extra"] = {}
    elif problem == "missing_session":
        del sessions["s-held"]
    elif problem == "missing_episode":
        sessions["s-held"] = {}
    elif problem == "unknown_episode":
        sessions["s-held"]["1"] = []
    elif problem == "leading_zero":
        sessions["s-held"] = {"00": [[0, 2]]}
    elif problem == "bad_range":
        sessions["s-held"]["0"] = [[0, 24]]
    elif problem == "wrong_schema":
        requested["schema_id"] = "unknown"
    elif problem == "unknown_field":
        requested["auto_label"] = True
    elif problem == "wrong_digest":
        digest = "0" * 64
    elif problem == "source_mismatch":
        archive.update(
            "s-held", "session_metadata.json", lambda row: row.update(session_id="s-dev")
        )
    elif problem in {"archive_destination", "aliased_archive_destination"}:
        folder = archive.directory / "s-held"
        if problem == "aliased_archive_destination":
            alias = tmp_path / "alias"
            alias.symlink_to(folder, target_is_directory=True)
            folder = alias
        out = folder / "manifest.json"
    elif problem == "symlinked_source":
        side = archive.directory / "s-held/sidecar/episode_000000.jsonl"
        copy = tmp_path / "linked-source"
        side.rename(copy)
        side.symlink_to(copy)
    data = json.dumps(requested)
    if problem == "duplicate_key":
        data = data.replace('"s-dev":', '"s-dev": {}, "s-dev":', 1)
    choices.write_text(data)
    original = {p: p.read_bytes() for p in archive.directory.rglob("*") if p.is_file()}
    assert cli(archive, choices, out, digest) == 2
    assert not out.exists()
    assert {p: p.read_bytes() for p in archive.directory.rglob("*") if p.is_file()} == original


def test_exclusive_publisher_preserves_winner_and_cleans_staging(tmp_path):
    from kedalion.sim.replay_index import publish_new

    dest = tmp_path / "published.json"

    def try_write(payload):
        try:
            publish_new(dest, payload)
        except FileExistsError:
            return False
        return True

    payloads = [b"first", b"second"]
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(try_write, payloads))
    assert sum(results) == 1
    assert dest.read_bytes() == payloads[results.index(True)]
    assert list(tmp_path.iterdir()) == [dest]
    with pytest.raises(FileExistsError):
        publish_new(dest, dest.read_bytes())


def test_publish_failure_leaves_no_partial_output(tmp_path, monkeypatch):
    from kedalion.sim.replay_index import publish_new

    def fail_link(self, target):
        raise OSError("injected publication failure")

    monkeypatch.setattr(Path, "hardlink_to", fail_link)
    with pytest.raises(OSError, match="injected"):
        publish_new(tmp_path / "manifest.json", b"full content")
    assert not list(tmp_path.iterdir())


def test_existing_link_inside_session_archive_cannot_redirect_temporary_staging(
    tmp_path, residual_draft, monkeypatch
):
    from kedalion.sim import replay_index

    archive = Fixture(tmp_path, residual_draft, "TELEOP_RECORD")
    annotations = tmp_path / "annotations.json"
    annotations.write_text(json.dumps(owner_choices(archive)))
    out = archive.directory / "s-held" / "existing-link"
    target = tmp_path / "outside.json"
    out.symlink_to(target)

    def no_stage_in_inputs(*args, **kwargs):
        pytest.fail("attempted staging under source archive")

    monkeypatch.setattr(replay_index, "TemporaryDirectory", no_stage_in_inputs)
    assert cli(archive, annotations, out) == 2
    assert out.is_symlink()
    assert not target.exists()
