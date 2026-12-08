"""Offline paired PARK candidate. No device interfaces or driver registrations."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import mujoco
import numpy as np

from kedalion.evidence.canonical import canonical_json_line
from kedalion.safety.limiter import LimitsConfig, clamp_step
from kedalion.safety.states import State
from kedalion.sim import cage_chunk_bench, model
from kedalion.sim.cage import CageChecker, CageConfig
from kedalion.sim.hygiene import ModelSettings
from kedalion.sim.park_path_study import command_path
from kedalion.sim.park_route_comparison import quarter_samples, validate_population
from kedalion.sim.replay_index import publish_new
from kedalion.sim.replay_residual_setup import compile_study_model
from kedalion.sim.study_inputs import config_snapshot

ORIGINAL = "bd8f0f3e3d590e058318d8f174db4ca6ebb2baa403d5467207da2bda7c676af6"
DESIGN = "docs/protocols/screened-park-comparison.md"


def lift_waypoint(start, assembled, mapping):
    data = mujoco.MjData(assembled)
    waypoint = dict(start)
    for arm in ("left", "right"):
        joint = arm + "_shoulder_lift"
        key = joint + ".pos"
        low, high = np.rad2deg(assembled.joint(joint).range)
        options = [
            start[key],
            np.clip(start[key] - 20, low, high),
            np.clip(start[key] + 20, low, high),
        ]

        def height(angle, key=key, arm=arm):
            data.qpos[:] = model.lerobot_to_model({**start, key: angle}, mapping)
            mujoco.mj_forward(assembled, data)
            return data.site(arm + "_gripperframe").xpos[2]

        waypoint[key] = float(max(options, key=height))
    return waypoint


def screened_route(start, lift, rest, caps, timeout, check):
    pose = start
    slow = {k: cap / 2 for k, cap in caps.items()}
    digest = hashlib.sha256(canonical_json_line(start))
    counts = Counter()
    issued = 0

    def screen(proposed):
        responses = []
        for quarter, q in quarter_samples([pose, proposed]):
            if quarter:
                responses.append(check(q).response)
                counts["samples"] += 1
        return responses

    def result(status):
        return dict(
            status=status,
            issued=issued,
            last_pose=pose,
            samples=counts["samples"],
            slow_steps=counts["slow"],
            trajectory_sha256=digest.hexdigest(),
        )

    for destination in (lift, rest):
        while pose != destination:
            if issued + 1 >= timeout:
                return result("TIMEOUT")
            proposed, _ = clamp_step(pose, destination, caps)
            responses = screen(proposed)
            if "HOLD" in responses:
                return result("REFUSED")
            if "SLOW" in responses:
                proposed, _ = clamp_step(pose, destination, slow)
                if "HOLD" in screen(proposed):
                    return result("REFUSED")
                counts["slow"] += 1
            pose = proposed
            issued += 1
            digest.update(canonical_json_line(pose))
    return result("ARRIVED")


def compare(root, original):
    raw = original.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ORIGINAL:
        raise ValueError("original cohort digest mismatch")
    archive = json.loads(raw)
    setup = archive["setup"]
    with config_snapshot(root, tuple(archive["config_sha256"])) as (snap, hashes):
        settings = ModelSettings.from_yaml(snap / "configs/sim/cage.yaml")
        cfg = CageConfig.from_yaml(snap / "configs/sim/cage.yaml")
        assembled, provenance = compile_study_model(
            root / settings.xml,
            settings,
            loader=lambda xml: model.bimanual_model(xml, tuple(setup["synthetic_base_offset_m"])),
        )
        units = model.load_unit_maps(snap / "configs/sim/joint_mapping.yaml")
        limits = LimitsConfig.from_yaml(snap / "configs/safety/limits.yaml")
    if any(archive[k] != v for k, v in provenance.items()):
        raise ValueError("model provenance differs")
    mapping = model.JointMapping.bimanual(units["left"], units["right"])
    caps = limits.caps_for(State.PARKING, mapping.lerobot_keys())
    enrolled = validate_population(archive, caps, hashes)
    timeout, still = limits.ticks(limits.park.timeout_s), limits.ticks(limits.park.still_s)
    rest = cage_chunk_bench._joint_frame(np.zeros(assembled.nq), mapping)
    if rest != setup["destination"]["goal"] or timeout != setup["timeout_ticks"]:
        raise ValueError("stock destination or timeout differs")
    cage = CageChecker(assembled, cfg, prefilter=True)

    def check(pose):
        return cage.check(model.lerobot_to_model(pose, mapping))

    rows = []
    rng = np.random.default_rng(20261208)
    fresh = [
        cage_chunk_bench._joint_frame(
            rng.uniform(assembled.jnt_range[:, 0], assembled.jnt_range[:, 1]), mapping
        )
        for _ in range(32)
    ]
    starts = [("original", i, archive["runs"][i]["start"]) for i in enrolled]
    starts.extend(("fresh", i, start) for i, start in enumerate(fresh))
    summary = {name: Counter() for name in ("original", "fresh")}
    for cohort, i, start in starts:
        row = dict(cohort=cohort, draw=i, start=start, start_response=check(start).response)
        rows.append(row)
        if row["start_response"] == "HOLD":
            summary[cohort]["excluded"] += 1
            continue
        stock = command_path(start, rest, caps, timeout, check)
        holds = sum(r["response"] == "HOLD" for r in stock[1:])
        if cohort == "original" and holds != archive["runs"][i]["n_interior_hold"]:
            raise ValueError("stock replay differs from enrolled cohort")
        lift = lift_waypoint(start, assembled, mapping)
        candidate = screened_route(start, lift, rest, caps, timeout, check)
        row.update(
            lift=lift, stock_hold_ticks=holds, stock_issued=len(stock) - 1, candidate=candidate
        )
        counts = summary[cohort]
        counts["eligible"] += 1
        counts["stock_crossings"] += bool(holds)
        counts[candidate["status"]] += 1
        counts["arrived_with_still_budget"] += (
            candidate["status"] == "ARRIVED" and candidate["issued"] + still < timeout
        )
        counts["stock_crossing_and_candidate_arrived"] += (
            bool(holds) and candidate["status"] == "ARRIVED"
        )
    return dict(
        scope="SIMULATION_ONLY",
        deployment_permission="NONE",
        original_sha256=ORIGINAL,
        design_sha256=model.file_sha256(root / DESIGN),
        runner_sha256=model.file_sha256(__file__),
        configs=hashes,
        model=provenance,
        still_ticks=still,
        timeout=timeout,
        historical_excluded=archive["counts"]["excluded_start_hold"],
        summary=summary,
        rows=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    publish_new(args.out, canonical_json_line(compare(Path.cwd(), args.original)))
