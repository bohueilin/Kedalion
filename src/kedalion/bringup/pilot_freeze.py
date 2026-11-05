"""Gate 1 pilot thresholds: measured on the 10-episode pilot, then frozen (appendix Table 6).

measure: the reviewer's keep/reject label for every pilot episode (review.json, written after
watching each episode and before this command) and the session's Gate 1 sidecars
(gate1/episode_<k>/, Task 7.27) are sealed with pilot.json: the per-joint leader step p99.9 and
the per-task median duration that G4's fill_pilot_thresholds derives from the kept episodes,
each episode's Gate 1 verdict under those thresholds, and the false-reject rate (kept episodes
that Gate 1 would not admit, PASS being the only admitted verdict, over the kept episodes; Table
6 gate governance). Table 6 states no bound on the rate, so block1-09-gate1-pilot is RECORDED
and the owner reads it before the freeze.
freeze: re-derives pilot.json from the sealed sidecars and labels, refuses unless it is equal,
the record binds the evidence and the config still carries the qa_gate_version the pilot ran
under, then writes both thresholds into configs/gates/episode_qa.yaml with a new
qa_gate_version (kedalion.bringup.freeze).

`uv run python -m kedalion.bringup.pilot_freeze measure --session-dir S --review R
 --evidence-dir E --run-id ID` and `... freeze --evidence-dir E --frozen-by NAME`
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from kedalion.gates.episode_qa import (
    EpisodeMeta,
    EpisodeQAConfig,
    SidecarTick,
    evaluate_episode,
    fill_pilot_thresholds,
)

QA_CONFIG = "configs/gates/episode_qa.yaml"
CRITERION = "block1-09-gate1-pilot"
FILLED = ("leader_spike_p999_deg_per_tick", "task_median_duration_s")
LABELS = ("keep", "reject")
Episode = tuple[list[SidecarTick], EpisodeMeta]


def pilot_report(
    episodes: Sequence[Episode], review: Mapping[str, str], cfg: EpisodeQAConfig, min_kept: int
) -> dict[str, Any]:
    """Thresholds from the kept episodes, every episode's verdict under them, false rejects."""
    labels = {meta.episode_index: review.get(str(meta.episode_index)) for _, meta in episodes}
    unlabeled = sorted(k for k, label in labels.items() if label not in LABELS)
    if unlabeled:
        raise ValueError(f"review needs keep or reject for episode(s) {unlabeled}")
    kept = [episode for episode in episodes if labels[episode[1].episode_index] == "keep"]
    if len(kept) < min_kept:
        raise ValueError(f"{len(kept)} kept pilot episodes < {min_kept} (Table 6 pilot)")
    filled = fill_pilot_thresholds(cfg, kept)
    verdicts = {m.episode_index: str(evaluate_episode(t, m, filled).verdict) for t, m in episodes}
    false = sorted(k for k, v in verdicts.items() if labels[k] == "keep" and v != "PASS")
    return {
        "qa_gate_version": cfg.qa_gate_version,
        "thresholds": {name: getattr(filled, name) for name in FILLED},
        "verdicts": {str(k): v for k, v in sorted(verdicts.items())},
        "kept": sorted(m.episode_index for _, m in kept),
        "false_rejects": false,
        "false_reject_rate": len(false) / len(kept),
    }


def sealed_episodes(evidence_dir: Path) -> list[Episode]:
    """The pilot sidecars as sealed: episode_<k>.meta.json and episode_<k>.ticks.jsonl."""
    folder = Path(evidence_dir)
    episodes = []
    for meta in sorted(folder.glob("episode_*.meta.json")):
        ticks = folder / meta.name.replace(".meta.json", ".ticks.jsonl")
        lines = ticks.read_bytes().splitlines()
        episodes.append(
            (
                [SidecarTick.model_validate_json(line) for line in lines],
                EpisodeMeta.model_validate_json(meta.read_bytes()),
            )
        )
    return episodes
