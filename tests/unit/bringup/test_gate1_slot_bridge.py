"""Current slot evidence must survive production Gate 1 conversion."""

import pytest

from kedalion.bringup.gate1_sidecar import gate1_episode
from kedalion.gates.episode_qa import EpisodeQAConfig, load_sidecar
from kedalion.gates.verdicts import Gate1Verdict
from tests.unit.bringup.test_gate1_sidecar import QA, REPO, meta_fields, record

V2 = EpisodeQAConfig.from_yaml(REPO / "configs/gates/episode_qa.yaml")


@pytest.mark.parametrize("cfg", [QA, V2])
def test_gate1_projects_source_stamps_only_for_v2(cfg, tmp_path, fake_bimanual, step_clock):
    raw, robot = record(tmp_path, fake_bimanual, step_clock)
    for index, row in enumerate(raw):
        row.update(
            slot_index=index,
            scheduled_ns=1_000_000_000 + index * 1_000_000_000 // 30,
            tick_start_ns=1_000_000_137 + index * 1_000_000_000 // 30,
        )
    dest = tmp_path / "converted"
    gate1_episode(raw, dest, cfg, **meta_fields(robot, recorded_frames=len(raw)))
    ticks, _ = load_sidecar(dest)
    for source, tick in zip(raw, ticks, strict=True):
        for key in ("slot_index", "scheduled_ns", "tick_start_ns"):
            if cfg.slot_timing:
                assert getattr(tick, key) == source[key]
            else:
                assert key not in tick.model_dump()


@pytest.mark.parametrize("trailing", [False, True])
def test_v2_refuses_explicit_skip_even_after_last_observation(
    tmp_path, fake_bimanual, step_clock, trailing
):
    raw, robot = record(tmp_path, fake_bimanual, step_clock)
    slot = len(raw) if trailing else 1
    raw.insert(
        slot,
        {
            "kind": "capture_skip",
            "phase": "record",
            "episode_index": 0,
            "slot_index": slot,
            "scheduled_ns": slot * 1_000_000_000 // 30,
        },
    )
    result = gate1_episode(raw, tmp_path / "converted", V2, **meta_fields(robot, recorded_frames=4))
    assert result.verdict == Gate1Verdict.INVALID_EVIDENCE
    assert len(result.findings) == 1
    assert "skipped" in result.findings[0].message and str(slot) in result.findings[0].message
    assert not (tmp_path / "converted").exists()
