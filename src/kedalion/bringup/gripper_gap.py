"""S9 gripper-vs-gripper threshold: measured on the accepted demos, then frozen (Table 8a S9).

Table 8a S9: inter-arm >= 40 mm except gripper-vs-gripper = (min observed in accepted demos) -
10 mm, floor 5 mm. G6's CageConfig.hold_m derives that threshold from
gripper_gripper_min_observed_m in configs/sim/cage.yaml; while the value is TBD-measure the jaw
pairs keep the inter-arm threshold.

measure: the accepted demos are the Gate 1 PASS episodes of one session (the latest verdict of
each episode in its gate1_ledger.jsonl, Task 7.24); fewer than gripper_gap.min_episodes of
configs/bringup/freeze_rules.yaml (appendix Table 4a Demonstrations: Task 1 100) refuses, as
does a joint mapping that is not identified (Table 8a S9 precondition). Every follower frame
(q_follower_deg of the episode's Gate 1 sidecar) goes through G6's public build_replay on the
committed configs and the follower calibrations; the smallest gripper_gripper distance of its
CageChecker is the measurement. The checker answers distances up to its widest slow band (the
query cap), so a minimum at the cap is only a lower bound and refuses: no accepted demo brings
the jaws that close, and the inter-arm rule stays. The episodes' sidecars, the ledger and both
calibration files are sealed with gap.json (the minimum, where it was seen, the derived
threshold, the query cap, build_replay's inputs), and the RECORDED block1-14-gripper-gap
record is written (S9 gives the rule, not a bound on the distance).
freeze: re-derives gap.json from the sealed bytes and refuses on any difference, on evidence
the record does not bind, or when the configs are no longer the ones the measurement ran on;
then writes gripper_gripper_min_observed_m with a config_version bump through
kedalion.bringup.freeze, whose load check requires the sealed threshold.

`uv run python -m kedalion.bringup.gripper_gap measure --session-dir S --calibration left=P
 --calibration right=P --evidence-dir E --run-id ID` and `... freeze --evidence-dir E
 --frozen-by NAME`, from the repository root (the model path in the sim config is relative)
"""

from __future__ import annotations

import argparse
import json
import math
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from kedalion.bringup.admission import admitted_episodes
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.freeze import RULES, FreezeRefused, bound_record, freeze
from kedalion.bringup.pilot_freeze import sealed_episodes
from kedalion.gates.episode_qa import EpisodeMeta, SidecarTick, load_sidecar
from kedalion.safety.config import load_yaml
from kedalion.sim.cage import CageConfig
from kedalion.sim.model import lerobot_to_model, load_unit_maps
from kedalion.sim.replay_setup import ReplaySetup, build_replay

CAGE = "configs/sim/cage.yaml"
MAPPING = "configs/sim/joint_mapping.yaml"
CRITERION = "block1-14-gripper-gap"
KEY = ("cage", "gripper_gripper_min_observed_m")
Episode = tuple[list[SidecarTick], EpisodeMeta]


def replay_setup(root: Path, calibrations: Mapping[str, Path]) -> ReplaySetup:
    """G6's replay setup on the committed sim configs (both arms, the measured placement)."""
    from kedalion.bringup.joint_map import require_identified_unit

    root = Path(root)
    for side, unit in load_unit_maps(root / MAPPING).items():
        require_identified_unit(root, side, unit)
    return build_replay(
        "bimanual", dict(calibrations), sim_config=root / CAGE, mapping=root / MAPPING
    )


def gap_report(episodes: Sequence[Episode], setup: ReplaySetup, min_episodes: int) -> dict:
    """The smallest gripper_gripper distance over every frame, and its derived threshold."""
    if len(episodes) < min_episodes:
        raise ValueError(f"{len(episodes)} Gate 1 PASS episodes < {min_episodes} (Table 4a)")
    checker = setup.checker
    cap = max(checker.config.slow_m(cls) for cls in checker.classes)
    best: tuple[float, int, int] = (math.inf, -1, -1)
    for ticks, meta in episodes:
        for tick in ticks:
            frame = {f"{key}.pos": value for key, value in tick.q_follower_deg.items()}
            qpos = lerobot_to_model(frame, setup.limits.joint_mapping)
            distance = checker.check(qpos).min_distance_m["gripper_gripper"]
            if distance < best[0]:
                best = (distance, meta.episode_index, tick.frame_index)
    distance, episode, frame = best
    if distance >= cap:
        raise ValueError(
            f"no accepted demo brings the jaws within {cap} m (the cage query cap); "
            "the inter-arm rule stays for the jaw pairs"
        )
    config = checker.config.model_copy(update={KEY[1]: distance})
    return {
        "episodes": sorted(meta.episode_index for _, meta in episodes),
        "min_observed_m": distance,
        "at": {"episode_index": episode, "frame_index": frame},
        "threshold_m": config.hold_m("gripper_gripper"),
        "query_cap_m": cap,
        "inputs": setup.inputs,
    }


def _min_episodes(root: Path) -> int:
    return int(load_yaml(Path(root) / RULES)["gripper_gap"]["min_episodes"])


def measure(
    root: Path,
    session_dir: Path,
    calibrations: Mapping[str, Path],
    evidence_dir: Path,
    run_id: str,
):
    """Seal the accepted demos with gap.json; write the RECORDED block1-14-gripper-gap record."""
    root, session = Path(root), Path(session_dir)
    ledger = session / "gate1_ledger.jsonl"
    folders = [session / "gate1" / f"episode_{k:06d}" for k in admitted_episodes(ledger)]
    setup = replay_setup(root, calibrations)
    report = gap_report([load_sidecar(f) for f in folders], setup, _min_episodes(root))
    files = {f"{f.name}.{name}": f / name for f in folders for name in ("meta.json", "ticks.jsonl")}
    files["gate1_ledger.jsonl"] = ledger
    files |= {f"calibration_{unit}.json": Path(path) for unit, path in calibrations.items()}
    seal_measurement(evidence_dir, {"gap.json": report}, files)
    record, path = record_measurement(
        root,
        evidence_dir,
        criterion=CRITERION,
        threshold="TBD-measure",
        comparator="record",
        unit="m",
        label="TBD-measure appendix Table 8a S9: min gripper-vs-gripper distance, accepted demos",
        measured_value=report["min_observed_m"],
        run_id=run_id,
    )
    return record, path, report


def freeze_gap(root: Path, evidence_dir: Path, frozen_by: str) -> dict[str, Any]:
    """Re-derive gap.json from its sealed bytes, then freeze the minimum (new config_version)."""
    root, evidence = Path(root), Path(evidence_dir)
    record = bound_record(root, CRITERION, evidence)
    report = json.loads((evidence / "gap.json").read_bytes())
    calibrations = {unit: evidence / f"calibration_{unit}.json" for unit in ("left", "right")}
    setup = replay_setup(root, calibrations)
    changed = sorted(k for k, v in setup.inputs.items() if report["inputs"].get(k) != v)
    if changed:
        raise FreezeRefused(f"the measurement ran on other inputs; changed since: {changed}")
    if gap_report(sealed_episodes(evidence), setup, _min_episodes(root)) != report:
        raise FreezeRefused("gap.json does not re-derive from the sealed sidecars")

    def check(path: Path) -> None:
        hold = CageConfig.from_yaml(path).hold_m("gripper_gripper")
        if not math.isclose(hold, report["threshold_m"]):
            raise ValueError(f"derived threshold {hold} m, sealed {report['threshold_m']} m")

    return freeze(
        root,
        CAGE,
        "config_version",
        {KEY: report["min_observed_m"]},
        {CRITERION: record},
        check=check,
        frozen_by=frozen_by,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gripper_gap")
    sub = parser.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure")
    m.add_argument("--session-dir", required=True, type=Path)
    m.add_argument("--calibration", action="append", required=True, metavar="UNIT=PATH")
    m.add_argument("--run-id", required=True)
    f = sub.add_parser("freeze")
    f.add_argument("--frozen-by", required=True)
    for p in (m, f):
        p.add_argument("--evidence-dir", required=True, type=Path)
        p.add_argument("--root", default=".", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "measure":
            pairs = dict(pair.split("=", 1) for pair in args.calibration)
            calibrations = {unit: Path(path) for unit, path in pairs.items()}
            record, path, report = measure(
                args.root, args.session_dir, calibrations, args.evidence_dir, args.run_id
            )
            print(json.dumps({k: report[k] for k in ("min_observed_m", "threshold_m", "at")}))
            print(f"{record.outcome} {path.as_posix()}")
        else:
            entry = freeze_gap(args.root, args.evidence_dir, args.frozen_by)
            print(f"froze {entry['config']} {entry['version'][0]} -> {entry['version'][1]}")
    except (OSError, ValueError, FreezeRefused) as error:
        print(f"gripper_gap: {error}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
