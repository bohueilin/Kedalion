import re
import shutil
import subprocess
from pathlib import Path

import pytest


def restore(archive, snapshot, scratch, *, checked_by_caller=False):
    protocol = (
        Path(__file__).resolve().parents[3] / "docs/protocols/storage-restore-rehearsal.md"
    ).read_text()
    fragment = re.search(r"```sh\n(.*?)\n```", protocol, re.DOTALL)
    assert fragment is not None
    command = 'step1_restore_prep "$1" "$2" "$3"'
    if checked_by_caller:
        command += " || exit 1"
    return subprocess.run(
        [
            "sh",
            "-c",
            fragment[1] + "\n" + command,
            "restore",
            str(archive),
            str(snapshot),
            str(scratch),
        ],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def copies(tmp_path):
    archive = tmp_path / "source archive"
    source = archive / "week0/step1-prep"
    source.mkdir(parents=True)
    (source / "bom.md").write_text("synthetic inventory\n")
    (source / "wiring.md").write_text("synthetic wiring\n")
    snapshot = tmp_path / "backup snapshot"
    shutil.copytree(archive, snapshot / "archive")
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    return archive, snapshot, scratch


def test_restores_from_backup_into_a_distinct_fresh_directory(copies):
    archive, snapshot, scratch = copies
    for expected in [1, 2]:
        result = restore(archive, snapshot, scratch)
        assert result.returncode == 0, result.stderr
        assert "Verified representative restore" in result.stdout
        assert len(list(scratch.iterdir())) == expected
    expected_bom = (archive / "week0/step1-prep/bom.md").read_bytes()
    for target in scratch.iterdir():
        assert (target / "step1-prep/bom.md").read_bytes() == expected_bom
        assert (target / "step1-prep/wiring.md").is_file()


@pytest.mark.parametrize("cause", ["changed", "missing", "source_as_scratch", "backup_as_scratch"])
def test_restore_refuses_mismatched_or_unusable_inputs(copies, cause):
    archive, snapshot, scratch = copies
    data = snapshot / "archive/week0/step1-prep/bom.md"
    if cause == "changed":
        data.write_text("wrong snapshot contents")
    if cause == "missing":
        data.unlink()
    if cause == "source_as_scratch":
        scratch = archive
    if cause == "backup_as_scratch":
        scratch = snapshot / "archive"
    result = restore(archive, snapshot, scratch)
    assert result.returncode != 0
    assert "Verified representative restore" not in result.stdout
    assert (archive / "week0/step1-prep/bom.md").read_text() == "synthetic inventory\n"


def test_failed_comparison_stops_when_the_caller_handles_the_function_status(copies):
    archive, snapshot, scratch = copies
    (snapshot / "archive/week0/step1-prep/wiring.md").write_text("mismatched restored wiring")
    result = restore(archive, snapshot, scratch, checked_by_caller=True)
    assert result.returncode != 0
    assert "Verified representative restore" not in result.stdout
