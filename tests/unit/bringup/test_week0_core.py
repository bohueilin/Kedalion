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
