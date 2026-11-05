"""Gate 1 config: Table 6 values load, pilot-derived values ship as TBD-measure."""

import re
from pathlib import Path

import pytest
import yaml

from kedalion.gates.episode_qa import EpisodeQAConfig

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "episode_qa.yaml"


def test_shipped_config_reproduces_the_table6_numbers():
    cfg = EpisodeQAConfig.from_yaml(CONFIG)
    fps = 30
    assert round(cfg.loop_period_p99_factor / fps, 4) == 0.04  # Table 6: p99 <= 40 ms
    assert round(cfg.camera_age_p99_factor / fps, 3) == 0.04  # Table 6: 40 ms at 30 fps
    assert round(cfg.camera_age_max_factor / fps, 4) == 0.0667  # Table 6: 66.7 ms
    tick_limit = cfg.velocity_spike_factor * cfg.follower_v_noload_deg_s / fps
    assert round(tick_limit, 1) == 11.3  # Table 6: 11.3 deg/tick at 30 Hz, 12 V
    assert cfg.duplicate_run_reject_at == {30: 3, 60: 2}


def test_pilot_derived_values_ship_as_tbd_measure():
    cfg = EpisodeQAConfig.from_yaml(CONFIG)
    assert cfg.follower_commissioned_peak_deg_s is None
    assert cfg.leader_spike_p999_deg_per_tick == {}
    assert cfg.task_median_duration_s == {}


def test_every_top_level_value_cites_a_table_row_or_tbd_measure():
    for line in CONFIG.read_text(encoding="utf-8").splitlines():
        if re.match(r"^[a-z0-9_]+:", line):
            comment = line.partition("  # ")[2]
            assert "Table " in comment or "TBD-measure" in comment, line


def test_unknown_key_and_unordered_band_are_rejected(tmp_path):
    data = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    bad = tmp_path / "bad.yaml"
    bad.write_text(yaml.safe_dump({**data, "surprise": 1}), encoding="utf-8")
    with pytest.raises(ValueError, match="Extra inputs are not permitted"):
        EpisodeQAConfig.from_yaml(bad)
    bad.write_text(yaml.safe_dump({**data, "duration_band": [3.0, 0.5]}), encoding="utf-8")
    with pytest.raises(ValueError, match="low < high"):
        EpisodeQAConfig.from_yaml(bad)
