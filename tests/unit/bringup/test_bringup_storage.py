from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from kedalion.bringup.storage import CodecNotFrozen, free_gb, load_recording_config
from tests.unit.bringup.test_eval_bundle import root as evaluation_root  # noqa: F401
from tests.unit.bringup.test_slot_clock import archived

REPO = Path(__file__).resolve().parents[3]
CONFIG = REPO / "configs/data/recording.yaml"


def test_committed_config_is_not_frozen_yet():
    assert load_recording_config(CONFIG, require_frozen=False).rgb_encoder.vcodec == "libsvtav1"
    with pytest.raises(CodecNotFrozen, match="frozen is false"):
        load_recording_config(CONFIG)


def test_frozen_requires_measured_values(tmp_path):
    data = yaml.safe_load(CONFIG.read_text())
    data["frozen"] = True
    path = tmp_path / "recording.yaml"
    path.write_text(yaml.safe_dump(data))
    with pytest.raises(CodecNotFrozen, match="measured bytes"):
        load_recording_config(path)
    data.update(measured_bytes_per_episode=31_457_280, measured_episode_s=25.0)
    path.write_text(yaml.safe_dump(data))
    assert load_recording_config(path).measured_bytes_per_episode == 31_457_280


def test_free_gb_is_positive(tmp_path, monkeypatch):
    monkeypatch.undo()  # drop the ample_disk fixture and read the real disk
    assert free_gb(tmp_path) > 0


def test_capture_space_uses_destination_volume_and_reports_budget(tmp_path, monkeypatch):
    from kedalion.bringup import storage

    visited = []
    available = 128 * 1024**2

    def disk_usage(path):
        visited.append(path)
        return SimpleNamespace(free=available)

    monkeypatch.setattr(storage.shutil, "disk_usage", disk_usage)
    volume = tmp_path / "capture-volume"
    volume.mkdir()
    alias = tmp_path / "archive"
    alias.symlink_to(volume, target_is_directory=True)
    destination = alias / "datasets" / "new"
    required = (128 + 4 * 15) * 1024**2
    with pytest.raises(storage.InsufficientCaptureSpace, match=f"{available} .*{required}"):
        storage.require_capture_space(destination, 0.5, 30)
    assert visited == [volume]
    assert not destination.exists()

    available = required
    storage.require_capture_space(destination, 0.5, 30)


def test_slot_refuses_low_space_before_reserving_or_launching(
    evaluation_root,  # noqa: F811
    monkeypatch,
    capsys,
):
    from kedalion.bringup import eval_cli, storage

    evidence, _, args = archived(evaluation_root)
    monkeypatch.setattr(storage.shutil, "disk_usage", lambda _: SimpleNamespace(free=1))

    def unexpected_launch(*args):
        pytest.fail("worker launched without the required capture space")

    assert eval_cli.run_slot(args, unexpected_launch) == 2
    assert "1 bytes available" in capsys.readouterr().out
    assert not list((evidence / "logs").glob("slot_*.attempt.json"))
