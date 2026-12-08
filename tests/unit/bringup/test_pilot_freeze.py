import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup.freeze import FREEZE_LOG, RULES, FreezeRefused
from kedalion.bringup.pilot_freeze import (
    CRITERION,
    QA_CONFIG,
    freeze_pilot,
    main,
    measure,
    pilot_report,
)
from kedalion.gates.episode_qa import EpisodeQAConfig, evaluate_episode, write_sidecar
from kedalion.gates.planted import clean_episode, plant_velocity_spike

REPO = Path(__file__).resolve().parents[3]


def timed_clean_episode():
    ticks, meta = clean_episode()
    for i, tick in enumerate(ticks):
        scheduled = 100_000_000_000 + i * 1_000_000_000 // meta.fps
        ticks[i] = tick.model_copy(
            update={"slot_index": i, "scheduled_ns": scheduled, "tick_start_ns": scheduled}
        )
    return ticks, meta


def episodes(n=10, spike_at=None):
    """G4's synthetic clean control n times (one copy with G4's planted velocity spike)."""
    ticks, meta = timed_clean_episode()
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


KEEP_ALL = {str(k): "keep" for k in range(10)}


@pytest.fixture
def root(tmp_path):
    for rel in ("tools/verify_bundle.py", QA_CONFIG, RULES):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    return tmp_path


def pilot_session(tmp_path, review):
    session = tmp_path / "session"
    for ticks, meta in episodes():
        write_sidecar(session / "gate1" / f"episode_{meta.episode_index:06d}", ticks, meta)
    path = tmp_path / "review.json"
    path.write_text(json.dumps(review), encoding="utf-8")
    return session, path


def test_measure_then_freeze_writes_the_thresholds_with_a_new_gate_version(root, tmp_path):
    session, review = pilot_session(tmp_path, KEEP_ALL)
    evidence = tmp_path / "archive" / "pilot"
    record, path, report = measure(root, session, review, evidence, "block1-pilot-1")
    assert (record.outcome, record.measured_value) == ("RECORDED", 0.0)
    assert path.name == f"{CRITERION}.json"
    entry = freeze_pilot(root, evidence, "R. Roe")
    cfg = EpisodeQAConfig.from_yaml(root / QA_CONFIG)
    assert entry["version"] == ["gate1-v2.0.0", "gate1-v2.1.0"]
    assert cfg.qa_gate_version == "gate1-v2.1.0"
    filled = report["thresholds"]["leader_spike_p999_deg_per_tick"]
    assert cfg.leader_spike_p999_deg_per_tick == filled
    assert CRITERION in (root / QA_CONFIG).read_text(encoding="utf-8")  # cited in the comment
    result = evaluate_episode(*timed_clean_episode(), cfg)
    assert (result.verdict, [f.id for f in result.findings]) == ("PASS", ["motion.velocity_prior"])
    with pytest.raises(FreezeRefused, match="config is newer"):
        freeze_pilot(root, evidence, "R. Roe")


def test_freeze_refuses_without_the_record_or_with_changed_evidence(root, tmp_path):
    evidence = tmp_path / "archive" / "pilot"
    with pytest.raises(FreezeRefused, match="no exit record"):
        freeze_pilot(root, evidence, "R. Roe")
    session, review = pilot_session(tmp_path, KEEP_ALL)
    measure(root, session, review, evidence, "block1-pilot-1")
    ticks = evidence / "episode_000003.ticks.jsonl"
    ticks.write_bytes(ticks.read_bytes()[:-1])
    args = ["freeze", "--evidence-dir", str(evidence), "--frozen-by", "R. Roe", "--root", str(root)]
    assert main(args) == 2
    assert not (root / FREEZE_LOG).exists()
    assert EpisodeQAConfig.from_yaml(root / QA_CONFIG).qa_gate_version == "gate1-v2.0.0"
