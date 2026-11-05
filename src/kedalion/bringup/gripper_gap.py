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

import math
from collections.abc import Mapping, Sequence
from pathlib import Path

from kedalion.gates.episode_qa import EpisodeMeta, SidecarTick
from kedalion.sim.model import lerobot_to_model
from kedalion.sim.replay_setup import ReplaySetup, build_replay

CAGE = "configs/sim/cage.yaml"
MAPPING = "configs/sim/joint_mapping.yaml"
CRITERION = "block1-14-gripper-gap"
KEY = ("cage", "gripper_gripper_min_observed_m")
Episode = tuple[list[SidecarTick], EpisodeMeta]


def replay_setup(root: Path, calibrations: Mapping[str, Path]) -> ReplaySetup:
    """G6's replay setup on the committed sim configs (both arms, the measured placement)."""
    root = Path(root)
    return build_replay(
        "bimanual", dict(calibrations), sim_config=root / CAGE, mapping=root / MAPPING
    )


def gap_report(episodes: Sequence[Episode], setup: ReplaySetup, min_episodes: int) -> dict:
    """The smallest gripper_gripper distance over every frame, and its derived threshold."""
    if len(episodes) < min_episodes:
        raise ValueError(f"{len(episodes)} Gate 1 PASS episodes < {min_episodes} (Table 4a)")
    status = setup.limits.joint_mapping.status()
    if set(status.values()) != {"identified"}:
        raise ValueError(f"joint mapping not identified (Table 8a S9 precondition): {status}")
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
