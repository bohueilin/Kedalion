"""Compare host cage-check wall time at bracketed jaw clearances (Table 5, D-T)."""

import argparse
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np

from kedalion.bringup.timing import summarize
from kedalion.sim import cage as cage_module
from kedalion.sim.cage import CageChecker, CageConfig
from kedalion.sim.cpu_loop_bench import OFFSET_M
from kedalion.sim.engine import engine_record
from kedalion.sim.hygiene import ModelSettings
from kedalion.sim.model import bimanual_model, file_sha256
from kedalion.sim.replay_index import publish_new
from kedalion.sim.replay_residual_setup import compile_pinned_model


def _poses(checker):
    indices = [
        int(checker.model.joint(arm + "_shoulder_pan").qposadr[0]) for arm in ("left", "right")
    ]

    def pan(angle):
        pose = np.zeros(checker.model.nq)
        pose[indices] = angle, -angle
        return pose, checker.check(pose)

    result = {"rest": pan(0.0)}
    for name, boundary in (("hold", checker.config.hold_m("gripper_gripper")), ("contact", 0.0)):
        # Same synthetic fixture as the pinned cage equivalence test. Bisect to floating-
        # point resolution. These angles describe the model fixture, never a rig command.
        lo, hi = 0.45, 0.70
        above, below = pan(lo), pan(hi)
        if (
            not above[1].min_distance_m["gripper_gripper"]
            > boundary
            >= below[1].min_distance_m["gripper_gripper"]
        ):
            raise ValueError(f"simulation fixture does not bracket the jaw {name} boundary")
        while lo < (mid := (lo + hi) / 2) < hi:
            point = pan(mid)
            if point[1].min_distance_m["gripper_gripper"] > boundary:
                lo, above = mid, point
            else:
                hi, below = mid, point
        result[name + "_above"] = above
        result[name + "_at_or_below"] = below
    return result


def time_poses(poses, methods, count, clock):
    """Pair both implementations at each pose, rotating poses and alternating first method."""
    if type(count) is not int or count <= 0 or not poses:
        raise ValueError("need at least one pose and a positive sample count per pose")
    names = list(poses)
    samples = {name: {False: [], True: []} for name in names}
    for repetition in range(count):
        for offset in range(len(names)):
            name = names[(offset + repetition) % len(names)]
            pose, reference = poses[name]
            for mode in (True, False) if repetition % 2 else (False, True):
                check = methods[mode]
                start = clock()
                result = check(pose)
                duration = clock() - start
                if result != reference:
                    raise ValueError(f"cage implementations disagree at {name}")
                if duration < 0:
                    raise ValueError("host interval clock went backwards")
                samples[name][mode].append(duration)
    result = {}
    for name, (pose, reference) in poses.items():
        result[name] = {
            "model_qpos_rad": pose.tolist(),
            **asdict(reference),
            "timing": {
                label: {
                    "samples_ns": samples[name][mode],
                    "nearest_rank_ns": asdict(summarize(samples[name][mode])),
                }
                for mode, label in ((False, "all_pairs"), (True, "prefilter"))
            },
        }
    return result


def benchmark(root, count):
    path = root / "configs/sim/cage.yaml"
    digest = file_sha256(path)
    settings = ModelSettings.from_yaml(path)
    xml = root / settings.xml
    cage = CageConfig.from_yaml(path)
    manifest_hash = file_sha256(xml.parent / "SHA256SUMS")
    model = compile_pinned_model(xml, settings, loader=lambda path: bimanual_model(path, OFFSET_M))
    checkers = {mode: CageChecker(model, cage, prefilter=mode) for mode in (False, True)}
    poses = _poses(checkers[False])
    for pose, reference in poses.values():
        if checkers[True].check(pose) != reference:
            raise ValueError("cage results disagree at setup")
    if file_sha256(path) != digest or file_sha256(xml.parent / "SHA256SUMS") != manifest_hash:
        raise ValueError("cage settings changed during setup")
    return {
        "schema_id": "kedalion.cage-pose-bench.v1",
        "scope": "SIMULATION_ONLY",
        "deployment_permission": "NONE",
        "units": "nanoseconds per CageChecker.check",
        "sampling": (
            "serial paired calls, rotating pose order, alternating first method per repetition; "
            "setup excluded"
        ),
        "samples_per_pose_per_method": count,
        "config_sha256": digest,
        "engine": engine_record(),
        "model_files_sha256sums_digest": manifest_hash,
        "checker_source_sha256": file_sha256(cage_module.__file__),
        "benchmark_source_sha256": file_sha256(__file__),
        "xml_sha256": settings.xml_sha256,
        "menagerie_commit": settings.menagerie_commit,
        "fixture": {
            "right_base_offset_m": list(OFFSET_M),
            "right_base_yaw_rad": 0.0,
            "coordinate_space": "model joint radians",
        },
        "jaw_hold_m": cage.hold_m("gripper_gripper"),
        "clock": time.get_clock_info("perf_counter").implementation,
        "poses": time_poses(
            poses, {mode: c.check for mode, c in checkers.items()}, count, time.perf_counter_ns
        ),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--samples-per-pose", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.samples_per_pose <= 0:
            raise ValueError("samples-per-pose must be positive")
        if args.out.exists() or args.out.is_symlink():
            raise ValueError("output already exists")
        report = benchmark(args.root, args.samples_per_pose)
        publish_new(
            args.out, (json.dumps(report, separators=(",", ":"), allow_nan=False) + "\n").encode()
        )
    except (OSError, ValueError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
