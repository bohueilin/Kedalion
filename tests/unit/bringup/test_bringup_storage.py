from pathlib import Path

import pytest
import yaml

from kedalion.bringup.storage import CodecNotFrozen, free_gb, load_recording_config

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


def test_free_gb_is_positive(tmp_path):
    assert free_gb(tmp_path) > 0
