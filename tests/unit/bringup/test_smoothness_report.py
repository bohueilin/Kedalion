"""Offline Table 7d smoothness reports use measured follower positions and actual intervals."""

import hashlib
import json

import pytest

from kedalion.sim.model import MOTORS


def motion(steps, *, phase="record", period=33_333_333, jitter=0):
    rows = []
    pos = 0
    for i, step in enumerate([0, *steps]):
        pos += step
        q = {f"{side}_{name}.pos": 0.0 for side in ("left", "right") for name in MOTORS}
        q["left_shoulder_pan.pos"] = 3 * pos
        q["left_wrist_roll.pos"] = 4 * pos
        q["right_gripper.pos"] = pos  # jaw is not one of the five scored joints
        stamp = period * i + (jitter if i % 2 else 0)
        rows.append(
            {
                "phase": phase,
                "episode_index": 0,
                "tick": i,
                "flags": [],
                "read_error": None,
                "t_bus_read_end": stamp,
                "t_send_end": stamp + 1,
                "q_follower": q,
                "a_clamped": {},
            }
        )
    return rows


def capture(tmp_path, name, rows):
    path = tmp_path / name
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    return path


def test_body_speed_uses_l2_over_measured_joints_and_excludes_dwells(tmp_path):
    from kedalion.bringup.smoothness_report import measure_episode

    steps = [0, 0.03125, 1, 2, 3, 3, 4, 4, 4, 3, 3, 2, 1, 0.03125, 0]
    path = capture(tmp_path, "episode.jsonl", motion(steps))
    report = measure_episode(path, "record")
    assert report["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert report["observed_ticks"] == 16
    left = report["arms"]["left"]
    assert len(left["segments"]) == 1
    seg = left["segments"][0]
    assert (seg["first_tick"], seg["last_tick"]) == (2, 13)
    assert seg["peak_deg_s"] == pytest.approx(20 / 0.033333333)
    assert seg["velocity_peaks"] == 1
    assert left["trimmed_or_dwell_intervals"] == 4
    assert seg["sparc"] < -1
    right = report["arms"]["right"]
    assert right["segments"] == []
    assert right["trimmed_or_dwell_intervals"] == 15


@pytest.mark.parametrize(
    "break_type", ["hold", "failed", "tick_gap", "clock_gap", "same_slot", "park"]
)
def test_no_speed_interval_bridges_a_discontinuity(tmp_path, break_type):
    from kedalion.bringup.smoothness_report import measure_episode

    rows = motion([1] * 24)
    if break_type == "hold":
        rows[12]["flags"] = ["HOLD_ENABLE_RELEASED"]
    elif break_type == "failed":
        rows[12].update(
            q_follower=None, read_error="TimeoutError", flags=["READ_FAIL"], t_send_end=None
        )
    elif break_type == "park":
        rows[12]["flags"] = ["PARK"]
    elif break_type == "tick_gap":
        del rows[12]
    elif break_type == "clock_gap":
        for row in rows[12:]:
            row["t_bus_read_end"] += 33_333_333
            row["t_send_end"] += 33_333_333
    else:
        rows[12]["t_bus_read_end"] = rows[11]["t_bus_read_end"] + 1
        rows[12]["t_send_end"] = rows[12]["t_bus_read_end"] + 1
    report = measure_episode(capture(tmp_path, "episode.jsonl", rows), "record")
    segments = report["arms"]["left"]["segments"]
    assert len(segments) == 2
    assert segments[0]["last_tick"] < segments[1]["first_tick"]
    assert all(not (s["first_tick"] < 12 < s["last_tick"]) for s in segments)
    if break_type == "tick_gap":
        assert report["missing_tick_ids"] == 1
    if break_type in {"clock_gap", "same_slot"}:
        assert report["timing"]["off_grid_restarts"] >= 1


def test_subslot_jitter_uses_actual_dt_and_does_not_interpolate(tmp_path):
    from kedalion.bringup.smoothness_report import measure_episode

    rows = motion([1] * 12, jitter=2_000_000)
    report = measure_episode(capture(tmp_path, "jitter.jsonl", rows), "record")
    assert report["timing"]["off_grid_restarts"] == 0
    assert report["timing"]["intervals"] == 12
    assert report["timing"]["min_dt_ns"] == 31_333_333
    peak = report["arms"]["left"]["segments"][0]["peak_deg_s"]
    assert peak == pytest.approx(5 / 0.031333333)


def test_minimum_duration_is_three_tenths_of_a_measured_second(tmp_path):
    from kedalion.bringup.smoothness_report import measure_episode

    rows = motion([1] * 9, period=33_333_333)
    before = measure_episode(capture(tmp_path, "brief.jsonl", rows), "record")
    assert before["arms"]["left"]["short_intervals"] == 9
    assert before["arms"]["left"]["segments"] == []
    rows[-1]["t_bus_read_end"] += 3
    rows[-1]["t_send_end"] += 3
    after = measure_episode(capture(tmp_path, "long.jsonl", rows), "record")
    assert after["arms"]["left"]["segments"][0]["duration_ns"] == 300_000_000


@pytest.mark.parametrize(
    "corruption", ["backward", "mixed", "bad_numeric", "flags", "tick_dup", "phase"]
)
def test_corrupt_archives_refuse(tmp_path, corruption):
    from kedalion.bringup.smoothness_report import measure_episode

    rows = motion([1] * 12)
    if corruption == "backward":
        rows[2]["t_bus_read_end"] = rows[1]["t_bus_read_end"]
    elif corruption == "mixed":
        rows[1]["episode_index"] = 4
    elif corruption == "bad_numeric":
        rows[1]["q_follower"]["left_wrist_flex.pos"] = True
    elif corruption == "flags":
        rows[1]["flags"] = "HOLD"
    elif corruption == "tick_dup":
        rows[2]["tick"] = 1
    else:
        rows[1]["phase"] = "reset"
    with pytest.raises(ValueError):
        measure_episode(capture(tmp_path, "invalid.jsonl", rows), "record")


def test_reports_policy_and_reference_distributions_with_counts_and_bound_code(tmp_path, capsys):
    from kedalion.bringup.smoothness_report import METHOD, main

    ref = capture(tmp_path, "ref.jsonl", motion([1] * 12))
    a = capture(tmp_path, "a.jsonl", motion([1] * 12, phase="rollout"))
    b = capture(tmp_path, "b.jsonl", motion([1, 2, 3, 3, 3, 3, 3, 3, 3, 3, 2, 1], phase="rollout"))
    args = ["--method", METHOD, "--teleop", str(ref), "--policy", f"A={a}", "--policy", f"A={b}"]
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["method"]["id"] == METHOD
    assert all(len(digest) == 64 for digest in result["method"]["code_sha256"].values())
    assert result["ldlj"] == "DEFERRED"
    assert result["groups"]["teleop"]["episodes"] == 1
    policy = result["groups"]["A"]["arms"]["left"]
    peaks = policy["velocity_peaks_per_episode"]
    assert peaks == {"n": 2, "median": 0.5, "q1": 0.25, "q3": 0.75, "iqr": 0.5}
    assert policy["sparc_per_segment"]["n"] == 2
    assert result["groups"]["A"]["arms"]["right"]["sparc_per_segment"]["median"] is None
    assert len(result["sources"]) == 3
    assert main([*args, "--policy", f"B={a}"]) == 2
    output = capsys.readouterr()
    assert "duplicate" in output.err
    assert not output.out


@pytest.mark.parametrize(
    "fields",
    [
        {"packet_error": {"left/shoulder_pan": 4}},
        {"status_byte": "Failed poll"},
        {"status_byte": {"right/gripper": 1}},
        {"telemetry": {"Present_Current": "ConnectionError"}},
    ],
)
def test_report_excludes_visible_bus_errors_despite_retained_measured_coordinates(tmp_path, fields):
    from kedalion.bringup.smoothness_report import measure_episode

    rows = motion([1] * 24)
    rows[12].update(fields)
    report = measure_episode(capture(tmp_path, "bad-read.jsonl", rows), "record")
    assert report["excluded_observations"] == {"bus_error": 1}
    assert len(report["arms"]["left"]["segments"]) == 2


def test_single_read_cannot_establish_zero_velocity_peaks(tmp_path):
    from kedalion.bringup.smoothness_report import measure_episode

    report = measure_episode(capture(tmp_path, "one.jsonl", motion([])), "record")
    assert report["arms"]["left"]["velocity_peaks"] is None
    assert report["timing"]["intervals"] == 0


def test_documented_opt_in_command_scores_two_fixture_files(tmp_path, capsys):
    import shlex
    from pathlib import Path

    from kedalion.bringup.smoothness_report import main

    doc = (
        Path(__file__).resolve().parents[3] / "docs/protocols/trajectory-smoothness.md"
    ).read_text()
    line = next(
        s
        for s in doc.replace("\\\n", " ").splitlines()
        if "-m kedalion.bringup.smoothness_report" in s
    )
    command = shlex.split(line)
    args = command[command.index("kedalion.bringup.smoothness_report") + 1 :]
    ref = capture(tmp_path, "teleop.jsonl", motion([1] * 15))
    candidate = capture(tmp_path, "policy.jsonl", motion([1] * 15, phase="rollout"))
    args = [
        value.replace("$TELEOP_SIDECAR", str(ref)).replace("$POLICY_SIDECAR", str(candidate))
        for value in args
    ]
    assert main(args) == 0
    assert set(json.loads(capsys.readouterr().out)["groups"]) == {"teleop", "A"}
