"""Gate 1 clean control: pinned bytes, a wrist_roll seam crossing, pilot fill."""

from pathlib import Path

import pytest

from kedalion.evidence.canonical import sha256_hex
from kedalion.gates.episode_qa import (
    EpisodeQAConfig,
    fill_pilot_thresholds,
    write_sidecar,
)
from kedalion.gates.planted import JOINTS, TASK, clean_episode
from kedalion.gates.qa_metrics import step_magnitudes, unwrap_deg

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "episode_qa.yaml"
CLEAN_TICKS_SHA256 = "42a1968946d0215b9f74b6be9ede6157577b565d689eb97793750846573200bb"
CLEAN_META_SHA256 = "753501c4ebe231c543f78cd019a42c1eefabd7677f8369e719fd2450fffb6e35"
TBD_FIELDS = {"leader_spike_p999_deg_per_tick", "task_median_duration_s"}


def test_clean_control_bytes_are_pinned(tmp_path):
    write_sidecar(tmp_path / "clean", *clean_episode())
    assert sha256_hex((tmp_path / "clean" / "ticks.jsonl").read_bytes()) == CLEAN_TICKS_SHA256
    assert sha256_hex((tmp_path / "clean" / "meta.json").read_bytes()) == CLEAN_META_SHA256


def test_clean_control_crosses_the_wrist_roll_seam():
    ticks, _ = clean_episode()
    roll = [tick.q_follower_deg["wrist_roll"] for tick in ticks]
    assert max(step_magnitudes(roll)) > 300.0  # raw seam jump
    assert max(step_magnitudes(unwrap_deg(roll))) < 1.0  # physical motion


def test_pilot_fill_replaces_only_the_tbd_measure_fields():
    cfg = EpisodeQAConfig.from_yaml(CONFIG)
    filled = fill_pilot_thresholds(cfg, [clean_episode()])
    assert filled.task_median_duration_s == {TASK: pytest.approx(3.311)}
    assert set(filled.leader_spike_p999_deg_per_tick) == set(JOINTS)
    assert filled.leader_spike_p999_deg_per_tick["wrist_roll"] < 1.0  # unwrapped
    assert filled.model_dump(exclude=TBD_FIELDS) == cfg.model_dump(exclude=TBD_FIELDS)
