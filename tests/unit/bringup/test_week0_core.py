import json
import shutil
from pathlib import Path

import pytest
import yaml

from kedalion.bringup import week0_core

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def root(tmp_path):
    for rel in (
        "tools/verify_bundle.py",
        "configs/bringup/week0.yaml",
        "configs/data/recording.yaml",
    ):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    return tmp_path


def test_storage_row(root, monkeypatch, capsys):
    monkeypatch.setenv("HF_LEROBOT_HOME", str(root))
    monkeypatch.setattr(week0_core, "free_gb", lambda path: 412.5)
    argv = [
        "storage",
        "--evidence-dir",
        str(root / "a/st"),
        "--run-id",
        "week0-st-1",
        "--backup-target",
        "external SSD KD-BACKUP-1",
        "--root",
        str(root),
    ]
    assert week0_core.main(argv) == 0
    assert capsys.readouterr().out == "PASS exit/week0-02-storage-free-space.json free_gb=412.5\n"


def storage_args(root, evidence, backup="backup volume", run_id="week0-st-1"):
    return [
        "storage",
        "--root",
        str(root),
        "--evidence-dir",
        str(evidence),
        "--run-id",
        run_id,
        "--backup-target",
        backup,
    ]


@pytest.mark.parametrize(
    ("dataset", "backup", "run_id", "reason"),
    [
        ("", "backup volume", "week0-st-1", "HF_LEROBOT_HOME"),
        ("   ", "backup volume", "week0-st-1", "HF_LEROBOT_HOME"),
        ("regular-file", "backup volume", "week0-st-1", "directory"),
        ("missing", "backup volume", "week0-st-1", "directory"),
        ("dataset link", "", "week0-st-1", "backup"),
        ("dataset link", "   ", "week0-st-1", "backup"),
        ("dataset link", "backup volume", "invalid id", "run-id"),
    ],
)
def test_invalid_storage_inputs_leave_evidence_name_available(
    root, monkeypatch, dataset, backup, run_id, reason
):
    monkeypatch.chdir(root)
    (root / "regular-file").touch()
    (root / "data volume").mkdir()
    (root / "dataset link").symlink_to(root / "data volume", target_is_directory=True)
    monkeypatch.setenv("HF_LEROBOT_HOME", dataset)
    measured_paths = []

    def sample(path):
        measured_paths.append(path.resolve())
        return 130.0

    monkeypatch.setattr(week0_core, "free_gb", sample)
    evidence = root / "measurement"
    with pytest.raises(SystemExit, match=reason):
        week0_core.main(storage_args(root, evidence, backup, run_id))
    assert measured_paths == []
    assert not evidence.exists()
    assert not (root / "exit").exists()

    monkeypatch.setenv("HF_LEROBOT_HOME", "dataset link")
    assert week0_core.main(storage_args(root, evidence)) == 0
    assert measured_paths == [root / "data volume"]
    assert json.loads((evidence / "storage.json").read_bytes())["backup_target"] == "backup volume"


def test_storage_remeasurement_preserves_failure_and_stops_at_final_pass(root, monkeypatch):
    monkeypatch.setenv("HF_LEROBOT_HOME", str(root))
    samples = iter([99.0, 100.0, 101.0])
    monkeypatch.setattr(week0_core, "free_gb", lambda path: next(samples))
    assert week0_core.main(storage_args(root, root / "first")) == 1
    criterion = "week0-02-storage-free-space"
    row = root / "exit" / f"{criterion}.json"
    first = row.read_bytes()
    assert week0_core.main(storage_args(root, root / "second", run_id="week0-st-2")) == 0
    assert (root / "exit" / "superseded" / f"{criterion}--1.json").read_bytes() == first
    passed = row.read_bytes()
    with pytest.raises(FileExistsError, match="passed row is final"):
        week0_core.main(storage_args(root, root / "third", run_id="week0-st-3"))
    assert not (root / "third").exists()
    assert row.read_bytes() == passed
    assert next(samples) == 101.0


def test_codec_row_fails_until_frozen(root, capsys):
    argv = [
        "codec",
        "--evidence-dir",
        str(root / "a/c1"),
        "--run-id",
        "week0-codec-1",
        "--root",
        str(root),
    ]
    assert week0_core.main(argv) == 1
    assert "FAIL exit/week0-03-codec-frozen.json" in capsys.readouterr().out
    data = yaml.safe_load((root / "configs/data/recording.yaml").read_text())
    data.update(frozen=True, measured_bytes_per_episode=31_457_280, measured_episode_s=25.0)
    (root / "configs/data/recording.yaml").write_text(yaml.safe_dump(data))
    argv[2], argv[4] = str(root / "a/c2"), "week0-codec-2"
    assert week0_core.main(argv) == 0
    assert json.loads((root / "a/c2/codec.json").read_bytes())["frozen"] is True
