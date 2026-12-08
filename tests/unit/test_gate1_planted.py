"""Gate 1 planted defects MUST fail; the clean control MUST pass (stored bytes)."""

from pathlib import Path

import pytest

from kedalion.gates.episode_qa import (
    EpisodeQAConfig,
    evaluate_episode,
    fill_pilot_thresholds,
    load_sidecar,
)
from kedalion.gates.planted import PLANTED, clean_episode, write_fixture_set
from kedalion.gates.verdicts import Gate1Verdict

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "episode_qa_v1.yaml"


def _frozen() -> EpisodeQAConfig:
    return fill_pilot_thresholds(EpisodeQAConfig.from_yaml(CONFIG), [clean_episode()])


def test_the_design_list_of_planted_defects_is_covered():
    assert set(PLANTED) == {
        "timestamp_skew",
        "dropped_frames",
        "velocity_spike",
        "stale_calibration_hash",
    }


@pytest.mark.parametrize(
    ("name", "verdict", "finding_id"),
    [
        ("timestamp_skew", Gate1Verdict.HOLD, "camera.age_p99"),
        ("dropped_frames", Gate1Verdict.HOLD, "camera.arrival_gap"),
        ("velocity_spike", Gate1Verdict.HOLD, "motion.velocity_spike"),
        ("stale_calibration_hash", Gate1Verdict.INVALID_EVIDENCE, "calibration.hash"),
    ],
)
def test_planted_defect_must_fail(tmp_path, name, verdict, finding_id):
    paths = write_fixture_set(tmp_path)
    result = evaluate_episode(*load_sidecar(paths[name]), _frozen())
    assert result.verdict == verdict
    assert finding_id in {f.id for f in result.findings}
    assert not result.admitted


def test_clean_control_must_pass(tmp_path):
    paths = write_fixture_set(tmp_path)
    result = evaluate_episode(*load_sidecar(paths["clean_control"]), _frozen())
    assert result.verdict == Gate1Verdict.PASS
    assert [f.id for f in result.findings] == ["motion.velocity_prior"]
