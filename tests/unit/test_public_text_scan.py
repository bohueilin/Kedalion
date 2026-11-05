import subprocess
from pathlib import Path

import pytest

from kedalion import public_text as pt

WORD = "safe"  # claims-policy:allow
USER_PATH = "/" + "Users/alice"


def git(root: Path, *args: str) -> None:
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(
        ["git", *identity, "-c", "commit.gpgsign=false", *args],
        cwd=root,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-b", "main")
    (tmp_path / ".gitignore").write_text("ignored/\n")
    return tmp_path


def test_scan_repo_reports_untracked_files_and_skips_ignored_ones(repo: Path) -> None:
    (repo / "notes.md").write_text(f"intro\na {WORD} arm\n")
    (repo / "ignored").mkdir()
    (repo / "ignored" / "x.md").write_text(f"{WORD}\n")
    assert pt.scan_repo(repo) == [f"notes.md:2: claim: {WORD}"]


def test_scan_repo_reports_local_path_with_file_and_line(repo: Path) -> None:
    (repo / "run.sh").write_text(f"echo ok\ncd {USER_PATH}\n")
    assert pt.scan_repo(repo) == [f"run.sh:2: local-path: {USER_PATH}"]


def test_scan_repo_skips_binary_files_and_exempts_uv_lock_from_claims(repo: Path) -> None:
    (repo / "mesh.stl").write_bytes(b"\x00\x01" + USER_PATH.encode())
    (repo / "uv.lock").write_text('name = "certifi"\n')  # claims-policy:allow
    assert pt.scan_repo(repo) == []


def test_scan_history_finds_a_violation_removed_from_the_working_tree(repo: Path) -> None:
    (repo / "notes.md").write_text(f"{WORD}\n")
    git(repo, "add", "notes.md")
    git(repo, "commit", "-m", "add")
    git(repo, "rm", "-q", "notes.md")
    git(repo, "commit", "-m", "remove")
    assert pt.scan_repo(repo) == []
    problems = pt.scan_history(repo)
    assert len(problems) == 1
    assert problems[0].endswith(f" notes.md:1: claim: {WORD}")


def test_main_prints_problems_and_returns_1(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "notes.md").write_text(f"{WORD}\n")
    assert pt.main(["--root", str(repo)]) == 1
    assert capsys.readouterr().out.splitlines() == [
        f"notes.md:1: claim: {WORD}",
        "public text: 1 problem(s)",
    ]


def test_main_returns_0_on_a_clean_tree(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert pt.main(["--root", str(repo)]) == 0
    assert capsys.readouterr().out.splitlines() == ["public text: 0 problem(s)"]
