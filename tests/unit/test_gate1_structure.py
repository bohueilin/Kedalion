"""Gate 1 structural checks: a malformed sidecar is INVALID_EVIDENCE, no metrics."""

from pathlib import Path

import pytest

from kedalion.gates.episode_qa import EpisodeQAConfig, evaluate_episode
from kedalion.gates.planted import CAMERA, clean_episode
from kedalion.gates.verdicts import Gate1Verdict

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "episode_qa_v1.yaml"


def _replace(ticks, index, **update):
    changed = list(ticks)
    changed[index] = changed[index].model_copy(update=update)
    return changed


def _bad_seq(ticks):
    cam = ticks[10].cameras[CAMERA]
    return _replace(ticks, 10, cameras={CAMERA: cam.model_copy(update={"seq": cam.seq + 1})})


def _drop_gripper(ticks):
    q = {k: v for k, v in ticks[7].q_follower_deg.items() if k != "gripper"}
    return _replace(ticks, 7, q_follower_deg=q)


MUTATIONS = {
    "sidecar.too_short": lambda ticks, meta: (ticks[:1], meta),
    "sidecar.frame_index": lambda ticks, meta: (
        _replace(ticks, 5, frame_index=6),
        meta,
    ),
    "sidecar.time_order": lambda ticks, meta: (
        _replace(ticks, 5, t_loop_start_s=ticks[4].t_loop_start_s),
        meta,
    ),
    "sidecar.episode_window": lambda ticks, meta: (
        ticks,
        meta.model_copy(update={"t_end_s": ticks[-1].t_loop_start_s - 0.001}),
    ),
    "sidecar.keys": lambda ticks, meta: (_drop_gripper(ticks), meta),
    "camera.log_mismatch": lambda ticks, meta: (_bad_seq(ticks), meta),
}


def test_clean_control_has_no_structural_finding():
    result = evaluate_episode(*clean_episode(), EpisodeQAConfig.from_yaml(CONFIG))
    assert [f.id for f in result.findings if f.severity == "CRITICAL"] == []
    assert (result.episode_index, result.session_id) == (0, "session-0001")
    assert result.qa_gate_version == "gate1-v0.1.0"


@pytest.mark.parametrize("finding_id", sorted(MUTATIONS))
def test_structural_defect_is_invalid_evidence(finding_id):
    ticks, meta = MUTATIONS[finding_id](*clean_episode())
    result = evaluate_episode(ticks, meta, EpisodeQAConfig.from_yaml(CONFIG))
    assert result.verdict == Gate1Verdict.INVALID_EVIDENCE
    assert finding_id in {f.id for f in result.findings}
    assert {f.severity for f in result.findings} == {"CRITICAL"}  # metrics never ran
