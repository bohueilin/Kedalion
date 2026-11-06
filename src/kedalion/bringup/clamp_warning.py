"""Task 7.49: measure and freeze the Table 8c warning counter (owner decision D-A).

Only Gate-1 PASS episodes enter the replay, with the AUTONOMOUS slew caps. Each
window and last-sent target restarts at the episode boundary. No robot imports.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import deque
from pathlib import Path

from kedalion.bringup.admission import admitted_episodes
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.freeze import RULES, FreezeRefused, bound_record, freeze
from kedalion.bringup.pilot_freeze import sealed_episodes
from kedalion.evidence.canonical import sha256_hex
from kedalion.gates.episode_qa import load_sidecar
from kedalion.safety.config import load_yaml
from kedalion.safety.limiter import LimitsConfig, clamp_step
from kedalion.safety.states import State
from kedalion.stats import percentile_nearest_rank

LIMITS = "configs/safety/limits.yaml"
CRITERION = "block1-15-clamp-warning"


def require_speed(limits):
    if limits.measured_caps == "TBD-measure":
        raise ValueError("measured_caps is TBD-measure; run Task 7.50 first")


def warning_report(episodes, limits: LimitsConfig, rules: dict) -> dict:
    require_speed(limits)
    if len(episodes) < rules["min_episodes"]:
        raise ValueError(f"{len(episodes)} PASS episodes < {rules['min_episodes']}")
    cfg = limits.clamp_monitor
    window = round(cfg.saturation_window_s * limits.loop_hz)
    counts = []
    for ticks, _ in episodes:
        if not ticks:
            raise ValueError("empty admitted sidecar")
        sent = dict(ticks[0].q_follower_deg)
        caps = limits.caps_for(State.AUTONOMOUS_SUPERVISED, sent)
        recent: deque[bool] = deque(maxlen=window)
        for tick in ticks:
            sent, clamped = clamp_step(sent, dict(tick.a_raw), caps)
            recent.append(bool(clamped))
            counts.append(sum(recent))
    if len(counts) < rules["min_ticks"]:
        raise ValueError(f"{len(counts)} replay ticks < {rules['min_ticks']}")
    p = percentile_nearest_rank(counts, rules["percentile"])
    cap = min(
        cfg.saturation_consecutive_ticks - 1, math.floor(cfg.saturation_window_fraction * window)
    )
    desired = max(rules["floor_ticks"], math.ceil(rules["factor"] * p))
    return {
        "config_version": limits.config_version,
        "p999": p,
        "threshold": min(cap, desired),
        "cap": cap,
        "capped": desired > cap,
        "counts": counts,
        "episodes": len(episodes),
        "ticks": len(counts),
        "episode_indices": [meta.episode_index for _, meta in episodes],
    }


def measure(
    root: Path,
    session_dir: Path,
    evidence_dir: Path | None,
    run_id: str | None,
    *,
    dry_run=False,
    review_path=None,
):
    root, session = Path(root), Path(session_dir)
    limits = LimitsConfig.from_yaml(root / LIMITS)
    require_speed(limits)
    all_rules = load_yaml(root / RULES)
    rules = dict(all_rules["clamp_warning"])
    ledger = session / "gate1_ledger.jsonl"
    if dry_run:
        if review_path is None:
            raise ValueError("dry run needs the kept-pilot --review")
        review = json.loads(Path(review_path).read_bytes())
        all_folders = sorted((session / "gate1").glob("episode_*"))
        all_episodes = [load_sidecar(f) for f in all_folders]
        if any(review.get(str(m.episode_index)) not in ("keep", "reject") for _, m in all_episodes):
            raise ValueError("review needs keep or reject for every pilot episode")
        episodes = [(t, m) for t, m in all_episodes if review[str(m.episode_index)] == "keep"]
        rules["min_episodes"] = all_rules["pilot"]["min_kept_episodes"]
        return None, None, warning_report(episodes, limits, rules)
    if evidence_dir is None or run_id is None:
        raise ValueError("measurement needs --evidence-dir and --run-id")
    indices = admitted_episodes(ledger)
    if len(indices) < rules["min_episodes"]:
        raise ValueError(f"{len(indices)} PASS episodes < {rules['min_episodes']}")
    folders = [session / "gate1" / f"episode_{k:06d}" for k in indices]
    episodes = [load_sidecar(folder) for folder in folders]
    if [meta.episode_index for _, meta in episodes] != indices:
        raise ValueError("admitted sidecar episode indices do not match the ledger")
    report = warning_report(episodes, limits, rules)
    files = {f"{f.name}.{name}": f / name for f in folders for name in ("meta.json", "ticks.jsonl")}
    files |= {
        "gate1_ledger.jsonl": ledger,
        "limits.yaml": root / LIMITS,
        "freeze_rules.yaml": root / RULES,
    }
    seal_measurement(evidence_dir, {"warning.json": report}, files)
    record, path = record_measurement(
        root,
        evidence_dir,
        criterion=CRITERION,
        threshold="TBD-measure",
        comparator="record",
        unit="clamped ticks per window",
        label="TBD-measure Run 3 D-A; appendix Table 8a S6 and Table 8c warning",
        measured_value=float(report["threshold"]),
        run_id=run_id,
    )
    return record, path, report


def freeze_warning(root: Path, evidence_dir: Path, frozen_by: str):
    root, evidence = Path(root), Path(evidence_dir)
    require_speed(LimitsConfig.from_yaml(root / LIMITS))
    record = bound_record(root, CRITERION, evidence)
    for rel, sealed in ((LIMITS, "limits.yaml"), (RULES, "freeze_rules.yaml")):
        if sha256_hex((root / rel).read_bytes()) != sha256_hex((evidence / sealed).read_bytes()):
            raise FreezeRefused(f"{rel} changed since warning measurement; remeasure")
    episodes = sealed_episodes(evidence)
    if [meta.episode_index for _, meta in episodes] != admitted_episodes(
        evidence / "gate1_ledger.jsonl"
    ):
        raise FreezeRefused("sealed episodes do not match the PASS admission ledger")
    report = json.loads((evidence / "warning.json").read_bytes())
    limits = LimitsConfig.from_yaml(root / LIMITS)
    rules = load_yaml(root / RULES)["clamp_warning"]
    if warning_report(episodes, limits, rules) != report:
        raise FreezeRefused("warning.json does not re-derive from sealed sidecars")
    if report["capped"]:
        raise FreezeRefused("AUTONOMOUS caps are below the demonstrated speed; review Task 7.50")
    return freeze(
        root,
        LIMITS,
        "config_version",
        {("clamp_monitor", "warning_clamped_ticks_in_window"): report["threshold"]},
        {CRITERION: record},
        check=LimitsConfig.from_yaml,
        frozen_by=frozen_by,
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="clamp_warning")
    sub = parser.add_subparsers(dest="cmd", required=True)
    measure_parser = sub.add_parser("measure")
    measure_parser.add_argument("--session-dir", required=True, type=Path)
    measure_parser.add_argument("--run-id")
    measure_parser.add_argument("--dry-run", action="store_true")
    measure_parser.add_argument("--review", type=Path)
    freeze_parser = sub.add_parser("freeze")
    freeze_parser.add_argument("--frozen-by", required=True)
    for p in (measure_parser, freeze_parser):
        p.add_argument("--root", default=".", type=Path)
        p.add_argument("--evidence-dir", required=p is freeze_parser, type=Path)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "measure":
            record, path, report = measure(
                args.root,
                args.session_dir,
                args.evidence_dir,
                args.run_id,
                dry_run=args.dry_run,
                review_path=args.review,
            )
            print(json.dumps({k: report[k] for k in ("p999", "threshold", "cap", "capped")}))
            if args.dry_run:
                print("DRY_RUN: report only; no exit record or freeze")
                if report["capped"]:
                    print("STOP D-G: owner must choose the demonstration/AUTONOMOUS speed envelope")
            else:
                print(f"{record.outcome} {path.as_posix()}")
        else:
            entry = freeze_warning(args.root, args.evidence_dir, args.frozen_by)
            print(f"froze {entry['config']} {entry['version'][0]} -> {entry['version'][1]}")
    except (OSError, ValueError, FreezeRefused) as error:
        print(f"clamp_warning: {error}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
