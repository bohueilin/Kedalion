"""Stage 0: paired timing of production PolicyFeed chunk screening on synthetic model poses."""

from __future__ import annotations

import argparse
import math
import re
import sys
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np

from kedalion.bringup import policy_feed
from kedalion.bringup.config import Block1Config
from kedalion.evidence.canonical import canonical_json_line
from kedalion.safety import limiter
from kedalion.safety.limiter import LimitsConfig
from kedalion.sim import cage as cage_module
from kedalion.sim import cage_pose_bench
from kedalion.sim import model as model_module
from kedalion.sim.cage import CageChecker, CageConfig
from kedalion.sim.cage_pose_bench import _poses
from kedalion.sim.cpu_loop_bench import OFFSET_M
from kedalion.sim.engine import engine_record
from kedalion.sim.hygiene import ModelSettings
from kedalion.sim.model import (
    GRIPPER_FULL_SCALE,
    MOTORS,
    JointMapping,
    bimanual_model,
    file_sha256,
    lerobot_to_model,
    load_unit_maps,
)
from kedalion.sim.replay_index import publish_new
from kedalion.sim.replay_residual_setup import compile_pinned_model
from kedalion.stats import percentile_nearest_rank


def _joint_frame(qpos, mapping):
    values = {}
    for (prefix, unit), joints in zip(
        mapping.arms, np.reshape(qpos, (-1, len(MOTORS))), strict=True
    ):
        for motor, angle in zip(MOTORS, joints, strict=True):
            key = f"{prefix}{motor}.pos"
            if motor == "gripper":
                lo, hi = unit.gripper.model_rad_at_0, unit.gripper.model_rad_at_100
                if lo is None or hi is None or hi == lo:
                    raise ValueError("fixture requires distinct jaw endpoints")
                values[key] = float((angle - lo) * GRIPPER_FULL_SCALE / (hi - lo))
            else:
                joint = getattr(unit, motor)
                if joint.scale == 0:
                    raise ValueError("fixture requires invertible joint map")
                values[key] = math.degrees((angle - joint.offset_rad) / joint.scale)
    return values


def _fixture(checker, mapping, caps, n):
    if n < 2:
        raise ValueError("need at least two configured actions to distinguish first and last")
    model = checker.model
    # Nominal model ranges for this synthetic bench. Hardware uses per-unit calibration ranges.
    converted = [_joint_frame(model.jnt_range[:, end], mapping) for end in (0, 1)]
    ranges = {key: tuple(sorted((converted[0][key], converted[1][key]))) for key in caps}
    for key in caps:
        if key.endswith("gripper.pos"):
            ranges[key] = (0.0, GRIPPER_FULL_SCALE)
    poses = _poses(checker)
    rest = _joint_frame(poses["rest"][0], mapping)
    contact = _joint_frame(poses["contact_at_or_below"][0], mapping)
    jaw_above = _joint_frame(poses["hold_above"][0], mapping)

    def on_ray(t):
        return {k: rest[k] + t * (contact[k] - rest[k]) for k in rest}

    def check(values):
        return checker.check(lerobot_to_model(values, mapping))

    if check(rest).response == "HOLD" or check(contact).response != "HOLD":
        raise ValueError("model fixture does not bracket an overall cage HOLD")
    # Bisection uses the actual .pos -> model path, including unit-conversion roundoff.
    lo, hi = 0.0, 1.0
    while lo < (mid := (lo + hi) / 2) < hi:
        if check(on_ray(mid)).response == "HOLD":
            hi = mid
        else:
            lo = mid
    # Vary over up to one configured pan step ending on the non-HOLD side.
    span = min([lo] + [caps[k] / abs(contact[k] - rest[k]) for k in rest if contact[k] != rest[k]])
    approach = [on_ray(float(t)) for t in np.linspace(lo - span, lo, n)]
    chunks = {
        "rest": (rest, [rest] * n),
        "accepted_approach": (approach[0], approach),
        "first_contact": (approach[0], [contact, *approach[1:]]),
        "last_contact": (approach[0], [*approach[:-1], contact]),
        "jaw_hold_above": (jaw_above, [jaw_above] * n),
    }
    return chunks, ranges


def _trace(actions, start, caps, ranges, monitor, window, checker, mapping):
    visited = []

    def cage(action):
        observation = checker.check(lerobot_to_model(action, mapping))
        visited.append(asdict(observation))
        return observation.response

    reasons = policy_feed.screen_chunk(actions, start, caps, ranges, monitor, window, cage)
    first = None
    if reasons:
        m = re.search(r"(?:chunk )?action ([0-9]+)", reasons[0])
        if m is None:
            raise ValueError("screening refusal has no attributable action index")
        first = int(m[1])
    return {
        "reasons": reasons,
        "first_refusal_index": first,
        "cage_actions_visited": len(visited),
        "visited_cage_outcomes": visited,
    }


def _timing_series(values):
    return {
        "samples": values,
        "nearest_rank": {
            "n": len(values),
            "p50": percentile_nearest_rank(values, 0.5),
            "p99": percentile_nearest_rank(values, 0.99),
            "p999": percentile_nearest_rank(values, 0.999),
            "max": max(values),
        },
    }


def sample_chunks(chunks, reference, methods, count, elapsed, cpu):
    if type(count) is not int or count <= 0:
        raise ValueError("samples-per-chunk must be positive")
    names = list(chunks)
    samples = {
        name: {mode: {"elapsed_ns": [], "thread_cpu_ns": []} for mode in (False, True)}
        for name in names
    }
    for repetition in range(count):
        for offset in range(len(names)):
            name = names[(offset + repetition) % len(names)]
            start, actions = chunks[name]
            for mode in (True, False) if repetition % 2 else (False, True):
                measure = methods[mode]
                w0 = elapsed()
                c0 = cpu()
                reasons = measure(start, actions)
                cpu_ns = cpu() - c0
                wall_ns = elapsed() - w0
                if reasons != reference[name]["reasons"]:
                    raise ValueError(f"{name}: screening results disagree")
                if min(cpu_ns, wall_ns) < 0:
                    raise ValueError("interval clock went backwards")
                samples[name][mode]["elapsed_ns"].append(wall_ns)
                samples[name][mode]["thread_cpu_ns"].append(cpu_ns)
    return {
        name: {
            label: {
                metric: _timing_series(values) for metric, values in samples[name][mode].items()
            }
            for mode, label in ((False, "all_pairs"), (True, "prefilter"))
        }
        for name in names
    }


def benchmark(root, count):
    root = Path(root)
    if type(count) is not int or count <= 0:
        raise ValueError("samples-per-chunk must be positive")
    config = [
        "configs/sim/cage.yaml",
        "configs/sim/joint_mapping.yaml",
        "configs/bringup/block1.yaml",
        "configs/safety/limits.yaml",
    ]
    digests = {name: file_sha256(root / name) for name in config}
    settings = ModelSettings.from_yaml(root / config[0])
    cage = CageConfig.from_yaml(root / config[0])
    xml = root / settings.xml
    sums_file = xml.parent / "SHA256SUMS"
    manifest_sha = file_sha256(sums_file)
    sources = {
        "policy_feed": policy_feed.__file__,
        "cage": cage_module.__file__,
        "cage_pose_bench": cage_pose_bench.__file__,
        "model": model_module.__file__,
        "limiter": limiter.__file__,
        "cage_chunk_bench": __file__,
    }
    source_sha = {tag: file_sha256(path) for tag, path in sources.items()}
    model = compile_pinned_model(xml, settings, loader=lambda path: bimanual_model(path, OFFSET_M))
    units = load_unit_maps(root / config[1])
    mapping = JointMapping.bimanual(units["left"], units["right"])
    n = Block1Config.from_yaml(root / config[2]).policy_feed.n_action_steps
    limits = LimitsConfig.from_yaml(root / config[3])
    caps = limits.caps_for_mode("AUTONOMOUS", mapping.lerobot_keys())
    monitor = limits.clamp_monitor
    window = limits.ticks(monitor.saturation_window_s)
    checkers = {mode: CageChecker(model, cage, prefilter=mode) for mode in (False, True)}
    chunks, ranges = _fixture(checkers[False], mapping, caps, n)
    reference = {}
    for name, (start, actions) in chunks.items():
        traces = [
            _trace(actions, start, caps, ranges, monitor, window, c, mapping)
            for c in checkers.values()
        ]
        if traces[0] != traces[1]:
            raise ValueError(f"{name}: screening traces disagree")
        reference[name] = traces[0]
    for name, index in (
        ("rest", None),
        ("accepted_approach", None),
        ("first_contact", 0),
        ("last_contact", n - 1),
    ):
        reasons = [] if index is None else [f"CAGE_HIT:chunk action {index}"]
        if reference[name]["reasons"] != reasons:
            raise ValueError(
                f"{name}: fixture has unexpected screen result {reference[name]['reasons']}"
            )

    def runner(checker):
        def cage_response(action):
            return checker.check(lerobot_to_model(action, mapping)).response

        def screen(start, actions):
            return policy_feed.screen_chunk(
                actions, start, caps, ranges, monitor, window, cage_response
            )

        return screen

    timings = sample_chunks(
        chunks,
        reference,
        {mode: runner(check) for mode, check in checkers.items()},
        count,
        time.perf_counter_ns,
        time.thread_time_ns,
    )
    if (
        any(file_sha256(root / key) != value for key, value in digests.items())
        or file_sha256(sums_file) != manifest_sha
        or any(file_sha256(path) != source_sha[tag] for tag, path in sources.items())
    ):
        raise ValueError("screening inputs changed during measurement")
    return {
        "schema_id": "kedalion.cage-chunk-bench.v1",
        "scope": "SIMULATION_ONLY",
        "deployment_permission": "NONE",
        "n_action_steps": n,
        "sample_count_per_case_per_mode": count,
        "engine": engine_record(),
        "menagerie_commit": settings.menagerie_commit,
        "xml_sha256": settings.xml_sha256,
        "model_files_sha256sums_digest": manifest_sha,
        "config_sha256": digests,
        "source_sha256": source_sha,
        "window": (
            "one synchronous screen_chunk on the full ahead chunk, including .pos conversion, "
            "cage and applicable clamp check"
        ),
        "sampling": (
            "paired serial calls; rotate cases and alternate the first method; "
            "trace/setup and queue excluded"
        ),
        "clocks": {
            key: time.get_clock_info(key).implementation for key in ("perf_counter", "thread_time")
        },
        "fixture": {
            "right_base_offset_m": list(OFFSET_M),
            "right_base_yaw_rad": 0.0,
            "mapping_status": mapping.status(),
            "ranges_source": "model joint range; jaw 0..100",
            "ranges": ranges,
            "caps": caps,
            "jaw_hold_m": cage.hold_m("gripper_gripper"),
            "saturation_window_ticks": window,
        },
        "chunks": {
            name: {
                "start": start,
                "actions": actions,
                "screen": reference[name],
                "timing": timings[name],
            }
            for name, (start, actions) in chunks.items()
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=Path("."), type=Path)
    parser.add_argument("--samples-per-chunk", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.out.exists() or args.out.is_symlink():
            raise ValueError("output already exists")
        report = benchmark(args.root, args.samples_per_chunk)
        publish_new(args.out, canonical_json_line(report))
    except (ValueError, OSError) as error:
        print(f"chunk bench refused: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
