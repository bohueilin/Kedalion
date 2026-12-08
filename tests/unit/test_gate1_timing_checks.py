"""Gate 1 camera, loop, bus and encoder checks against the clean control."""

from pathlib import Path

import pytest

from kedalion.gates.episode_qa import (
    EpisodeQAConfig,
    evaluate_episode,
    fill_pilot_thresholds,
)
from kedalion.gates.planted import BUS, CAMERA, clean_episode
from kedalion.gates.verdicts import Gate1Verdict

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "episode_qa_v1.yaml"


def _frozen() -> EpisodeQAConfig:
    return fill_pilot_thresholds(EpisodeQAConfig.from_yaml(CONFIG), [clean_episode()])


def _replace(ticks, index, **update):
    changed = list(ticks)
    changed[index] = changed[index].model_copy(update=update)
    return changed


def _with_bus(ticks, index, **update):
    bus = ticks[index].buses[BUS].model_copy(update=update)
    return _replace(ticks, index, buses={BUS: bus})


def _overruns(ticks):
    for index in (10, 20, 30):
        ticks = _replace(ticks, index, slot_overrun=True)
    return ticks


def _frozen_camera(ticks):
    held = ticks[59].cameras[CAMERA].frame_hash
    for index in (60, 61, 62):
        cam = ticks[index].cameras[CAMERA].model_copy(update={"frame_hash": held})
        ticks = _replace(ticks, index, cameras={CAMERA: cam})
    return ticks


def _ids(result):
    return {f.id for f in result.findings}


def test_clean_control_passes_and_reports_its_metrics():
    result = evaluate_episode(*clean_episode(), _frozen())
    assert result.verdict == Gate1Verdict.PASS
    assert result.metrics["camera_age_p99_s.top"] == pytest.approx(0.016)
    assert result.metrics["loop_period_p99_s"] < 0.040
    assert result.metrics["achieved_frames_ratio"] > 0.9


@pytest.mark.parametrize(
    ("finding_id", "mutate"),
    [
        ("loop.overruns", lambda t, m: (_overruns(t), m)),
        (
            "loop.period_p99",
            lambda t, m: (
                _replace(t, 50, t_loop_start_s=t[50].t_loop_start_s + 0.02),
                m,
            ),
        ),
        (
            "loop.achieved_frames",
            lambda t, m: (t, m.model_copy(update={"t_end_s": m.t_end_s + 1.0})),
        ),
        ("bus.read_failed", lambda t, m: (_with_bus(t, 12, read_failed=True), m)),
        ("bus.status", lambda t, m: (_with_bus(t, 30, status={"elbow_flex": 32}), m)),
        ("camera.duplicate_run", lambda t, m: (_frozen_camera(t), m)),
        ("camera.duplicates", lambda t, m: (_frozen_camera(t), m)),
        (
            "encoder.drops",
            lambda t, m: (
                t,
                m.model_copy(update={"encoder_dropped_frames": {CAMERA: 2}}),
            ),
        ),
    ],
)
def test_timing_or_bus_defect_holds_the_episode(finding_id, mutate):
    result = evaluate_episode(*mutate(*clean_episode()), _frozen())
    assert result.verdict == Gate1Verdict.HOLD
    assert finding_id in _ids(result)


def test_missing_status_polls_and_encoder_check_are_invalid_evidence():
    ticks, meta = clean_episode()
    for index in range(len(ticks)):
        ticks = _with_bus(ticks, index, status=None)
    result = evaluate_episode(ticks, meta, _frozen())
    assert result.verdict == Gate1Verdict.INVALID_EVIDENCE
    assert "bus.status_missing" in _ids(result)
    ticks, meta = clean_episode()
    meta = meta.model_copy(update={"encoder_dropped_frames": {}})
    assert "encoder.missing" in _ids(evaluate_episode(ticks, meta, _frozen()))


def test_camera_rate_without_a_run_rule_is_not_evaluated():
    ticks, meta = clean_episode()
    meta = meta.model_copy(update={"cameras": {CAMERA: 45}})
    result = evaluate_episode(ticks, meta, _frozen())
    assert result.verdict == Gate1Verdict.CONDITIONAL
    assert "config.not_evaluated" in _ids(result)


def test_single_reply_packet_error_holds_episode_between_status_polls():
    ticks, meta = clean_episode()
    ticks = _with_bus(ticks, 12, status=None, packet_error={"shoulder_pan": 2})
    result = evaluate_episode(ticks, meta, _frozen())
    assert result.verdict is Gate1Verdict.HOLD
    assert "bus.packet_error" in _ids(result)
