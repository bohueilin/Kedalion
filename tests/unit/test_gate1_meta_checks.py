"""Gate 1 episode checks: thermal, calibration hash, photometric lock, duration."""

from pathlib import Path

import pytest

from kedalion.gates.episode_qa import (
    EpisodeQAConfig,
    evaluate_episode,
    fill_pilot_thresholds,
)
from kedalion.gates.planted import CAMERA, TASK, clean_episode
from kedalion.gates.verdicts import Gate1Verdict

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "episode_qa_v1.yaml"


def _frozen(**update) -> EpisodeQAConfig:
    cfg = fill_pilot_thresholds(EpisodeQAConfig.from_yaml(CONFIG), [clean_episode()])
    return cfg.model_copy(update=update)


def _meta(meta, field, **changes):
    return meta.model_copy(update={field: getattr(meta, field) | changes})


def _lock(meta, **update):
    lock = meta.photometric_locks[CAMERA].model_copy(update=update)
    return meta.model_copy(update={"photometric_locks": {CAMERA: lock}})


def _ids(result):
    return {f.id for f in result.findings}


def test_clean_control_passes_episode_checks():
    result = evaluate_episode(*clean_episode(), _frozen())
    assert result.verdict == Gate1Verdict.PASS
    assert result.metrics["duration_s"] == pytest.approx(3.311)
    assert result.metrics["photometric_ratio_error.top"] == pytest.approx(0.02)


@pytest.mark.parametrize(
    ("finding_id", "verdict", "mutate"),
    [
        (
            "thermal.end",
            Gate1Verdict.HOLD,
            lambda m: _meta(m, "temperature_end_c", elbow_flex=61.0),
        ),
        (
            "thermal.start",
            Gate1Verdict.HOLD,
            lambda m: _meta(m, "temperature_start_c", elbow_flex=56.0),
        ),
        (
            "thermal.rising",
            Gate1Verdict.HOLD,
            lambda m: _meta(m, "temperature_rise_60s_c", elbow_flex=0.5),
        ),
        (
            "thermal.keys",
            Gate1Verdict.INVALID_EVIDENCE,
            lambda m: m.model_copy(update={"temperature_end_c": {"gripper": 40.0}}),
        ),
        (
            "calibration.hash",
            Gate1Verdict.INVALID_EVIDENCE,
            lambda m: _meta(m, "dataset_calibration_sha256", extra_arm="f" * 64),
        ),
        (
            "photometric.missing",
            Gate1Verdict.INVALID_EVIDENCE,
            lambda m: m.model_copy(update={"photometric_locks": {}}),
        ),
        (
            "photometric.readback",
            Gate1Verdict.HOLD,
            lambda m: _lock(m, readback={"gain": 3}),
        ),
        (
            "photometric.ratio",
            Gate1Verdict.HOLD,
            lambda m: _lock(m, image_step_ratio=1.0),
        ),
    ],
)
def test_episode_level_defects(finding_id, verdict, mutate):
    ticks, meta = clean_episode()
    result = evaluate_episode(ticks, mutate(meta), _frozen())
    assert result.verdict == verdict
    assert finding_id in _ids(result)


def test_duration_outside_the_band_needs_review():
    result = evaluate_episode(*clean_episode(), _frozen(task_median_duration_s={TASK: 1.0}))
    assert result.verdict == Gate1Verdict.CONDITIONAL
    assert "episode.duration" in _ids(result)


def test_tbd_task_median_is_not_evaluated():
    result = evaluate_episode(*clean_episode(), EpisodeQAConfig.from_yaml(CONFIG))
    assert result.verdict == Gate1Verdict.CONDITIONAL
    assert any(f.id == "config.not_evaluated" and TASK in f.message for f in result.findings)
