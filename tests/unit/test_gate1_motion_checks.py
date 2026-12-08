"""Gate 1 motion and action checks: spikes, idle trim, end hold, clamps, flags."""

from pathlib import Path

import pytest

from kedalion.gates.episode_qa import (
    EpisodeQAConfig,
    evaluate_episode,
    fill_pilot_thresholds,
)
from kedalion.gates.planted import FPS, clean_episode
from kedalion.gates.verdicts import Gate1Verdict

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "episode_qa_v1.yaml"


def _frozen(**update) -> EpisodeQAConfig:
    cfg = fill_pilot_thresholds(EpisodeQAConfig.from_yaml(CONFIG), [clean_episode()])
    return cfg.model_copy(update=update)


def _replace(ticks, index, **update):
    changed = list(ticks)
    changed[index] = changed[index].model_copy(update=update)
    return changed


def _clamp(ticks, index):
    a_raw = ticks[index].a_raw
    sent = a_raw | {"elbow_flex": a_raw["elbow_flex"] - 1.0}
    return _replace(ticks, index, a_clamped=sent, clamped=True)


def _ids(result):
    return {f.id for f in result.findings}


def test_clean_control_passes_with_the_no_load_prior():
    result = evaluate_episode(*clean_episode(), _frozen())
    assert result.verdict == Gate1Verdict.PASS
    assert "motion.velocity_prior" in _ids(result)
    assert result.metrics["velocity_limit_deg_s"] == pytest.approx(1.25 * 270.3)
    assert result.metrics["end_hold_s"] >= 1.0


def test_tbd_leader_limits_make_the_clean_control_conditional():
    result = evaluate_episode(*clean_episode(), EpisodeQAConfig.from_yaml(CONFIG))
    assert result.verdict == Gate1Verdict.CONDITIONAL
    assert any(f.id == "config.not_evaluated" and "leader" in f.message for f in result.findings)


def test_commissioned_bound_replaces_the_prior_without_a_second_margin():
    # Run 3 P1-10 stores the Table 6 margin in the field: raw peak 20 -> bound 25.
    result = evaluate_episode(*clean_episode(), _frozen(follower_commissioned_peak_deg_s=25.0))
    assert result.metrics["velocity_limit_deg_s"] == pytest.approx(25.0)
    assert "motion.velocity_prior" not in _ids(result)
    assert result.verdict == Gate1Verdict.HOLD


def test_leader_step_above_the_pilot_p999_is_flagged():
    ticks, meta = clean_episode()
    a_raw = ticks[40].a_raw | {"elbow_flex": ticks[40].a_raw["elbow_flex"] + 5.0}
    ticks = _replace(ticks, 40, a_raw=a_raw, a_clamped=a_raw)
    result = evaluate_episode(ticks, meta, _frozen())
    assert result.verdict == Gate1Verdict.CONDITIONAL
    assert "motion.leader_spike" in _ids(result)


def test_leading_idle_is_trimmed_not_rejected():
    ticks, meta = clean_episode()
    for index in range(1, 21):
        ticks = _replace(ticks, index, q_follower_deg=ticks[0].q_follower_deg)
    result = evaluate_episode(ticks, meta, _frozen())
    assert result.verdict == Gate1Verdict.PASS
    assert result.trim_start_index == 20
    assert "motion.idle_trim" in _ids(result)


def test_short_end_hold_needs_review():
    ticks, meta = clean_episode()
    ticks = ticks[:69]
    meta = meta.model_copy(update={"t_end_s": ticks[-1].t_loop_start_s + 1 / FPS})
    result = evaluate_episode(ticks, meta, _frozen())
    assert result.verdict == Gate1Verdict.CONDITIONAL
    assert "motion.end_hold" in _ids(result)


@pytest.mark.parametrize(
    ("finding_id", "verdict", "mutate", "cfg_update"),
    [
        (
            "action.clamp_rate",
            Gate1Verdict.HOLD,
            lambda t: _clamp(_clamp(t, 10), 20),
            {},
        ),
        (
            "action.clamp_flag",
            Gate1Verdict.INVALID_EVIDENCE,
            lambda t: _replace(t, 10, clamped=True),
            {},
        ),
        (
            "supervisor.flags",
            Gate1Verdict.CONDITIONAL,
            lambda t: _replace(t, 10, watchdog_flag=True),
            {},
        ),
        (
            "motion.no_joints",
            Gate1Verdict.INVALID_EVIDENCE,
            lambda t: t,
            {"spike_joint_suffixes": ["no_such_joint"]},
        ),
    ],
)
def test_action_and_supervisor_findings(finding_id, verdict, mutate, cfg_update):
    ticks, meta = clean_episode()
    result = evaluate_episode(mutate(ticks), meta, _frozen(**cfg_update))
    assert result.verdict == verdict
    assert finding_id in _ids(result)
