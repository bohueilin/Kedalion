"""D-T host CPU timings on synthetic poses either side of two geometric boundaries."""

import itertools
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from kedalion.sim.cage import CageChecker, CageConfig
from kedalion.sim.model import bimanual_model

ROOT = Path(__file__).resolve().parents[2]


def test_cli_reconstructable_comparisons_and_unchanged_source(tmp_path, monkeypatch):
    from kedalion.sim import cage_pose_bench as bench

    out = tmp_path / "tail.json"
    monkeypatch.setattr(bench.time, "perf_counter_ns", itertools.count(step=170).__next__)
    args = ["--root", str(ROOT), "--samples-per-pose", "4", "--out", str(out)]
    assert bench.main(args) == 0
    snapshot = out.read_bytes()
    report = json.loads(snapshot)
    assert report["scope"] == "SIMULATION_ONLY"
    assert report["deployment_permission"] == "NONE"
    assert report["fixture"]["right_base_offset_m"] == [0.0, -0.4, 0.0]
    assert report["engine"]["mj_version_string"] == "3.17.0"
    assert len(report["config_sha256"]) == len(report["model_files_sha256sums_digest"]) == 64
    assert report["units"] == "nanoseconds per CageChecker.check"
    poses = report["poses"]
    assert set(poses) == {
        "rest",
        "hold_above",
        "hold_at_or_below",
        "contact_above",
        "contact_at_or_below",
    }
    for pose in poses.values():
        assert len(pose["model_qpos_rad"]) == 12
        for mode in ("all_pairs", "prefilter"):
            samples = pose["timing"][mode]
            assert samples["samples_ns"] == [170] * 4
            assert samples["nearest_rank_ns"] == {
                "n": 4,
                "p50": 170,
                "p99": 170,
                "p999": 170,
                "max": 170,
            }
    for boundary, limit in (("hold", report["jaw_hold_m"]), ("contact", 0.0)):
        above, below = [poses[f"{boundary}_{suffix}"] for suffix in ("above", "at_or_below")]
        assert above["min_distance_m"]["gripper_gripper"] > limit
        assert below["min_distance_m"]["gripper_gripper"] <= limit
    assert bench.main(args) == 2
    assert out.read_bytes() == snapshot


def test_interleaves_each_pair_and_fails_an_output_mismatch(repo_root):
    from kedalion.sim import cage_pose_bench as bench
    from kedalion.sim.cpu_loop_bench import OFFSET_M

    config = CageConfig.from_yaml(repo_root / "configs/sim/cage.yaml")
    model = bimanual_model(
        repo_root / "third_party/menagerie/robotstudio_so101/so101.xml", OFFSET_M
    )
    checks = {mode: CageChecker(model, config, prefilter=mode) for mode in (False, True)}
    q = np.zeros(model.nq)
    baseline = checks[False].check(q)
    order = []

    def runner(mode):
        def run(pose):
            order.append(mode)
            return checks[mode].check(pose)

        return run

    methods = {mode: runner(mode) for mode in checks}
    data = bench.time_poses({"rest": (q, baseline)}, methods, 4, itertools.count().__next__)
    assert order == [False, True, True, False, False, True, True, False]
    assert data["rest"]["response"] == baseline.response
    methods[True] = lambda pose: replace(baseline, violations=["planted deviation"])
    with pytest.raises(ValueError, match="disagree"):
        bench.time_poses({"rest": (q, baseline)}, methods, 1, itertools.count().__next__)


def test_refuses_bad_sampling_before_compiling_or_writing(tmp_path):
    from kedalion.sim.cage_pose_bench import main

    out = tmp_path / "out"
    assert main(["--root", str(tmp_path), "--samples-per-pose", "0", "--out", str(out)]) == 2
    assert not out.exists()
