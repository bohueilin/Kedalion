"""D-T timing exercises the production incoming-chunk screen with pinned synthetic poses."""

import itertools
import json
from pathlib import Path

import pytest

from kedalion.bringup import policy_feed
from kedalion.bringup.config import Block1Config
from kedalion.sim.model import file_sha256

ROOT = Path(__file__).resolve().parents[2]


def test_real_screening_records_actual_first_and_last_hold_and_full_accepted_chunk(
    tmp_path, monkeypatch
):
    from kedalion.sim import cage_chunk_bench as bench

    n = Block1Config.from_yaml(ROOT / "configs/bringup/block1.yaml").policy_feed.n_action_steps
    actual = []
    run = policy_feed.screen_chunk

    def spy(actions, *args):
        actual.append(len(actions))
        return run(actions, *args)

    monkeypatch.setattr(policy_feed, "screen_chunk", spy)
    monkeypatch.setattr(bench.time, "perf_counter_ns", itertools.count(step=211).__next__)
    monkeypatch.setattr(bench.time, "thread_time_ns", itertools.count(step=111).__next__)
    out = tmp_path / "chunks.json"
    args = ["--root", str(ROOT), "--samples-per-chunk", "3", "--out", str(out)]
    assert bench.main(args) == 0
    report = json.loads(out.read_bytes())
    assert report["scope"] == "SIMULATION_ONLY" and report["deployment_permission"] == "NONE"
    assert report["n_action_steps"] == n
    assert report["sample_count_per_case_per_mode"] == 3
    assert report["engine"]["mujoco_version"] == report["engine"]["mj_version_string"] == "3.17.0"
    assert report["config_sha256"]["configs/bringup/block1.yaml"] == file_sha256(
        ROOT / "configs/bringup/block1.yaml"
    )
    for name in ("policy_feed", "cage", "cage_pose_bench", "model", "limiter", "cage_chunk_bench"):
        assert len(report["source_sha256"][name]) == 64
    c = report["chunks"]
    assert set(c) == {
        "rest",
        "accepted_approach",
        "first_contact",
        "last_contact",
        "jaw_hold_above",
    }
    assert set(actual) == {n} and len(actual) >= len(c) * 2 * (1 + 3)
    assert c["rest"]["screen"]["reasons"] == []
    approach = c["accepted_approach"]
    assert len({a["left_shoulder_pan.pos"] for a in approach["actions"]}) == n
    assert approach["screen"]["first_refusal_index"] is None
    assert approach["screen"]["cage_actions_visited"] == n
    assert approach["screen"]["reasons"] == []
    for name, index in (("first_contact", 0), ("last_contact", n - 1)):
        result = c[name]["screen"]
        assert result["first_refusal_index"] == index
        assert result["reasons"] == [f"CAGE_HIT:chunk action {index}"]
        assert result["cage_actions_visited"] == index + 1
        assert result["visited_cage_outcomes"][-1]["response"] == "HOLD"
    jaw = c["jaw_hold_above"]["screen"]
    # Only the nominated jaw clearance is above its bound: full cage still sees the other pair.
    assert jaw["first_refusal_index"] == 0
    assert jaw["visited_cage_outcomes"][0]["response"] == "HOLD"
    assert (
        jaw["visited_cage_outcomes"][0]["min_distance_m"]["gripper_gripper"]
        > report["fixture"]["jaw_hold_m"]
    )
    for data in c.values():
        assert len(data["actions"]) == n
        for mode in ("all_pairs", "prefilter"):
            timing = data["timing"][mode]
            assert timing["elapsed_ns"]["samples"] == [211] * 3
            assert timing["thread_cpu_ns"]["samples"] == [111] * 3
            assert timing["elapsed_ns"]["nearest_rank"]["n"] == 3
            assert timing["thread_cpu_ns"]["nearest_rank"]["p999"] == 111
    original = out.read_bytes()
    assert bench.main(args) == 2
    assert out.read_bytes() == original


@pytest.mark.parametrize("fault", ["disagreement", "elapsed_backwards", "cpu_backwards"])
def test_sampling_refuses_incomparable_outputs_and_invalid_clocks(fault):
    from kedalion.sim.cage_chunk_bench import sample_chunks

    chunks = {"r": ({"j": 0}, [{"j": 0}])}
    reference = {"r": {"reasons": []}}

    def good(_start, _actions):
        return []

    elapsed = itertools.count(step=-1 if fault == "elapsed_backwards" else 1).__next__
    cpu = itertools.count(step=-1 if fault == "cpu_backwards" else 1).__next__
    check = {
        False: good,
        True: (lambda _start, _actions: ["CAGE_HIT:chunk action 0"])
        if fault == "disagreement"
        else good,
    }
    with pytest.raises(ValueError, match="disagree|backwards"):
        sample_chunks(chunks, reference, check, 2, elapsed, cpu)


def test_rotates_cases_and_alternates_first_method_for_paired_calls():
    from kedalion.sim.cage_chunk_bench import sample_chunks

    calls = []

    def call(mode):
        def invoke(start, _actions):
            calls.append((start["j"], mode))
            return []

        return invoke

    chunks = {k: ({"j": k}, [{"j": k}]) for k in ("a", "b")}
    expected = {k: {"reasons": []} for k in chunks}
    sample_chunks(
        chunks,
        expected,
        {m: call(m) for m in (False, True)},
        2,
        itertools.count().__next__,
        itertools.count().__next__,
    )
    assert calls == [
        ("a", False),
        ("a", True),
        ("b", False),
        ("b", True),
        ("b", True),
        ("b", False),
        ("a", True),
        ("a", False),
    ]


def test_bad_count_refuses_before_reading_any_model_or_opening_output(tmp_path):
    from kedalion.sim.cage_chunk_bench import main

    out = tmp_path / "chunks.json"
    assert main(["--root", str(tmp_path), "--samples-per-chunk", "0", "--out", str(out)]) == 2
    assert not out.exists()


def test_mutation_during_measurement_cannot_bind_the_wrong_config(tmp_path, monkeypatch):
    import shutil

    from kedalion.sim import cage_chunk_bench as bench

    (tmp_path / "third_party").symlink_to(ROOT / "third_party", target_is_directory=True)
    shutil.copytree(ROOT / "configs", tmp_path / "configs")
    original = bench.sample_chunks

    def change(*args):
        timings = original(*args)
        path = tmp_path / "configs/bringup/block1.yaml"
        path.write_bytes(path.read_bytes() + b"\n")
        return timings

    monkeypatch.setattr(bench, "sample_chunks", change)
    out = tmp_path / "no-report.json"
    assert bench.main(["--root", str(tmp_path), "--samples-per-chunk", "1", "--out", str(out)]) == 2
    assert not out.exists()


def test_p999_of_one_thousand_distinct_samples_is_the_second_largest():
    from kedalion.sim.cage_chunk_bench import sample_chunks

    def clock():
        stamp = 0
        for duration in range(1, 1001):
            for _ in range(2):
                yield stamp
                stamp += duration
                yield stamp

    def accepted(*_):
        return []

    result = sample_chunks(
        {"rest": ({}, [{}])},
        {"rest": {"reasons": []}},
        {False: accepted, True: accepted},
        1000,
        clock().__next__,
        clock().__next__,
    )
    for method in result["rest"].values():
        for series in method.values():
            assert series["nearest_rank"] == {
                "n": 1000,
                "p50": 500,
                "p99": 990,
                "p999": 999,
                "max": 1000,
            }
