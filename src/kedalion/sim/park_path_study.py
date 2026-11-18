"""Study S9 geometry along the commanded Table 8b PARK slew on the Stage 0 model."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

from kedalion.evidence.canonical import canonical_json_line
from kedalion.safety import limiter
from kedalion.safety.limiter import LimitsConfig, clamp_step
from kedalion.safety.states import State
from kedalion.sim import cage as cage_module
from kedalion.sim import cage_chunk_bench
from kedalion.sim import model as model_module
from kedalion.sim.cage import CageChecker, CageConfig
from kedalion.sim.cpu_loop_bench import OFFSET_M
from kedalion.sim.hygiene import ModelSettings
from kedalion.sim.model import (
    JointMapping,
    bimanual_model,
    file_sha256,
    lerobot_to_model,
    load_unit_maps,
)
from kedalion.sim.replay_index import publish_new
from kedalion.sim.replay_residual_setup import compile_study_model
from kedalion.sim.study_inputs import config_snapshot


def sample(tick, goal, check):
    result = check(goal)
    return {
        "tick": tick,
        "goal": goal,
        "response": result.response,
        "min_distance_m": result.min_distance_m,
        "hold_classes": sorted({pair.partition(":")[0] for pair in result.violations}),
    }


def command_path(start, destination, caps, timeout_ticks, check):
    """Evaluate the initial and issued goals. Supervisor.park_step suppresses the timeout write."""
    goal = dict(start)
    samples = [sample(0, goal, check)]
    for tick in range(1, timeout_ticks):
        if goal == destination:
            break
        goal, _ = clamp_step(goal, destination, caps)
        samples.append(sample(tick, goal, check))
    return samples


def study(root: Path, *, seed: int, starts: int):
    if type(starts) is not int or starts <= 0:
        raise ValueError("starts must be a positive integer")
    configs = (
        "configs/sim/cage.yaml",
        "configs/sim/joint_mapping.yaml",
        "configs/safety/limits.yaml",
    )
    sources = {
        "study": __file__,
        "limiter": limiter.__file__,
        "cage": cage_module.__file__,
        "model": model_module.__file__,
        "synthetic_joint_frame": cage_chunk_bench.__file__,
    }
    source_sha = {name: file_sha256(path) for name, path in sources.items()}
    with config_snapshot(root, configs) as (snap, digests):
        settings = ModelSettings.from_yaml(snap / configs[0])
        cage = CageConfig.from_yaml(snap / configs[0])
        model, provenance = compile_study_model(
            root / settings.xml, settings, loader=lambda xml: bimanual_model(xml, OFFSET_M)
        )
        units = load_unit_maps(snap / configs[1])
        mapping = JointMapping.bimanual(units["left"], units["right"])
        limits = LimitsConfig.from_yaml(snap / configs[2])
        caps = limits.caps_for(State.PARKING, mapping.lerobot_keys())
        timeout = limits.ticks(limits.park.timeout_s)
        destination = cage_chunk_bench._joint_frame(np.zeros(model.nq), mapping)
        fast, reference = (CageChecker(model, cage, prefilter=flag) for flag in (True, False))

        def fast_check(goal):
            return fast.check(lerobot_to_model(goal, mapping))

        def reference_check(goal):
            return reference.check(lerobot_to_model(goal, mapping))

        target = sample(0, destination, fast_check)
        if target["response"] == "HOLD":
            raise ValueError("synthetic common destination is already in a modeled HOLD")
        rng = np.random.default_rng(seed)
        runs = []
        audited_control = False
        for draw in range(starts):
            q = rng.uniform(model.jnt_range[:, 0], model.jnt_range[:, 1])
            start = cage_chunk_bench._joint_frame(q, mapping)
            first = sample(0, start, fast_check)
            row = {
                "draw": draw,
                "start": start,
                "start_response": first["response"],
                "commands_checked": 0,
                "first_interior_hold": None,
                "last_interior_hold_tick": None,
                "n_interior_hold": 0,
                "all_pairs_reproduced": False,
            }
            if first["response"] == "HOLD":
                row["outcome"] = "START_HOLD"
            else:
                samples = command_path(start, destination, caps, timeout, fast_check)
                holds = [r for r in samples[1:] if r["response"] == "HOLD"]
                row.update(
                    commands_checked=len(samples) - 1,
                    n_interior_hold=len(holds),
                    first_interior_hold=holds[0] if holds else None,
                    last_interior_hold_tick=holds[-1]["tick"] if holds else None,
                )
                if samples[-1]["goal"] != destination:
                    row["outcome"] = "TIMEOUT"
                elif holds:
                    row["outcome"] = "CROSSED_HOLD"
                else:
                    row["outcome"] = "CLEAR_AT_SAMPLED_GOALS"
                if holds or (not audited_control and row["outcome"] == "CLEAR_AT_SAMPLED_GOALS"):
                    if command_path(start, destination, caps, timeout, reference_check) != samples:
                        raise ValueError(f"cage implementations disagree on draw {draw}")
                    row["all_pairs_reproduced"] = True
                    if not holds:
                        audited_control = True
            runs.append(row)
        if any(file_sha256(path) != source_sha[name] for name, path in sources.items()):
            raise ValueError("a geometry or trajectory input changed during the study")
        outcomes = [r["outcome"] for r in runs]
        return {
            "schema_id": "kedalion.sim.park-path.v1",
            "scope": "SIMULATION_ONLY",
            "deployment_permission": "NONE",
            "seed": seed,
            **provenance,
            "config_sha256": digests,
            "source_sha256": source_sha,
            "setup": {
                "mapping_status": mapping.status(),
                "synthetic_base_offset_m": list(OFFSET_M),
                "synthetic_base_yaw_rad": 0.0,
                "destination": target,
                "caps": caps,
                "hold_threshold_m": {c: cage.hold_m(c) for c in fast.classes},
                "timeout_ticks": timeout,
            },
            "counts": {
                "draws": starts,
                "eligible_starts": starts - outcomes.count("START_HOLD"),
                "excluded_start_hold": outcomes.count("START_HOLD"),
                "completed_with_interior_hold": outcomes.count("CROSSED_HOLD"),
                "completed_without_interior_hold": outcomes.count("CLEAR_AT_SAMPLED_GOALS"),
                "timed_out": outcomes.count("TIMEOUT"),
            },
            "runs": runs,
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--starts", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.out.exists() or args.out.is_symlink():
            raise ValueError("choose an unused report path")
        report = study(args.root, seed=args.seed, starts=args.starts)
        publish_new(args.out, canonical_json_line(report))
    except (OSError, ValueError) as exc:
        print(f"PARK path study refused: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
