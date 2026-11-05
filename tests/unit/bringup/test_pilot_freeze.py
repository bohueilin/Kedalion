from pathlib import Path

import pytest

from kedalion.bringup.pilot_freeze import QA_CONFIG, pilot_report
from kedalion.gates.episode_qa import EpisodeQAConfig
from kedalion.gates.planted import clean_episode, plant_velocity_spike

REPO = Path(__file__).resolve().parents[3]


def episodes(n=10, spike_at=None):
    """G4's synthetic clean control n times (one copy with G4's planted velocity spike)."""
    ticks, meta = clean_episode()
    out = []
    for k in range(n):
        series = plant_velocity_spike(ticks, meta)[0] if k == spike_at else ticks
        out.append((series, meta.model_copy(update={"episode_index": k})))
    return out


def test_pilot_report_counts_kept_episodes_gate1_would_not_admit():
    cfg = EpisodeQAConfig.from_yaml(REPO / QA_CONFIG)
    pilot = episodes(n=11, spike_at=10)
    review = {str(k): "keep" for k in range(11)}
    report = pilot_report(pilot, review, cfg, 10)
    assert (report["verdicts"]["0"], report["verdicts"]["10"]) == ("PASS", "HOLD")
    assert (report["false_rejects"], report["false_reject_rate"]) == ([10], 1 / 11)
    meta = pilot[0][1]
    duration = meta.t_end_s - meta.t_start_s
    assert report["thresholds"]["task_median_duration_s"] == {meta.task: duration}
    assert pilot_report(pilot, review | {"10": "reject"}, cfg, 10)["false_reject_rate"] == 0.0
    with pytest.raises(ValueError, match="9 kept pilot episodes < 10"):
        pilot_report(pilot, review | {"10": "reject", "0": "reject"}, cfg, 10)
    with pytest.raises(ValueError, match="keep or reject"):
        pilot_report(pilot, {"0": "keep"}, cfg, 10)
