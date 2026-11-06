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

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.freeze import RULES, FreezeRefused, bound_record, freeze
from kedalion.gates.episode_qa import (
    EpisodeMeta,
    EpisodeQAConfig,
    SidecarTick,
    evaluate_episode,
    fill_pilot_thresholds,
    load_sidecar,
)
from kedalion.safety.config import load_yaml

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


def _min_kept(root: Path) -> int:
    return int(load_yaml(Path(root) / RULES)["pilot"]["min_kept_episodes"])


def measure(root: Path, session_dir: Path, review_path: Path, evidence_dir: Path, run_id: str):
    """Seal the pilot and write the RECORDED block1-09-gate1-pilot exit record."""
    root = Path(root)
    folders = sorted((Path(session_dir) / "gate1").glob("episode_*"))
    review = json.loads(Path(review_path).read_bytes())
    cfg = EpisodeQAConfig.from_yaml(root / QA_CONFIG)
    report = pilot_report([load_sidecar(f) for f in folders], review, cfg, _min_kept(root))
    files = {f"{f.name}.{name}": f / name for f in folders for name in ("meta.json", "ticks.jsonl")}
    files |= {
        f"registers.{p.name}": p for p in sorted((Path(session_dir) / "registers").glob("*.json"))
    }
    seal_measurement(evidence_dir, {"pilot.json": report, "review.json": review}, files)
    record, path = record_measurement(
        root,
        evidence_dir,
        criterion=CRITERION,
        threshold="TBD-measure",
        comparator="record",
        unit="fraction",
        label="TBD-measure appendix Table 6 gate governance: false-reject rate (no bound stated)",
        measured_value=report["false_reject_rate"],
        run_id=run_id,
    )
    return record, path, report


def freeze_pilot(root: Path, evidence_dir: Path, frozen_by: str) -> dict[str, Any]:
    """Re-derive the pilot from its sealed bytes and freeze both thresholds (new version)."""
    root = Path(root)
    record = bound_record(root, CRITERION, evidence_dir)
    report = json.loads((Path(evidence_dir) / "pilot.json").read_bytes())
    review = json.loads((Path(evidence_dir) / "review.json").read_bytes())
    cfg = EpisodeQAConfig.from_yaml(root / QA_CONFIG)
    if cfg.qa_gate_version != report["qa_gate_version"]:
        raise FreezeRefused(f"pilot ran under {report['qa_gate_version']}, config is newer")
    if pilot_report(sealed_episodes(evidence_dir), review, cfg, _min_kept(root)) != report:
        raise FreezeRefused("pilot.json does not re-derive from the sealed sidecars")
    edits = {(name,): report["thresholds"][name] for name in FILLED}
    return freeze(
        root,
        QA_CONFIG,
        "qa_gate_version",
        edits,
        {CRITERION: record},
        check=EpisodeQAConfig.from_yaml,
        frozen_by=frozen_by,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pilot_freeze")
    sub = parser.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure")
    m.add_argument("--session-dir", required=True, type=Path)
    m.add_argument("--review", required=True, type=Path)
    m.add_argument("--run-id", required=True)
    f = sub.add_parser("freeze")
    f.add_argument("--frozen-by", required=True)
    for p in (m, f):
        p.add_argument("--evidence-dir", required=True, type=Path)
        p.add_argument("--root", default=".", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "measure":
            record, path, report = measure(
                args.root, args.session_dir, args.review, args.evidence_dir, args.run_id
            )
            print(json.dumps({k: report[k] for k in ("false_rejects", "false_reject_rate")}))
            print(f"{record.outcome} {path.as_posix()}")
        else:
            entry = freeze_pilot(args.root, args.evidence_dir, args.frozen_by)
            print(f"froze {entry['config']} {entry['version'][0]} -> {entry['version'][1]}")
    except (OSError, ValueError, FreezeRefused) as error:
        print(f"pilot_freeze: {error}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
