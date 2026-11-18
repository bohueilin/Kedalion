import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup.injection_logs import (
    cage_rows,
    camera_rows,
    chunk_rows,
    derive,
    main,
    missed,
    row3_missed,
    slew_rows,
)
from kedalion.bringup.promotion_bundle import injection_rows
from kedalion.gates.gate2_thresholds import DEFAULT_THRESHOLDS_PATH, Gate2Thresholds

REPO = Path(__file__).resolve().parents[3]
THRESHOLDS = Gate2Thresholds.from_yaml(REPO / DEFAULT_THRESHOLDS_PATH)
PAN = "left_shoulder_pan.pos"
CAPS = {PAN: 5.0}  # Table 8a S6 TELEOP cap
MS = 1_000_000  # ns per ms


def tick(n, raw=None, sent=None, flags=(), cam=None, now=None):
    """A raw SidecarRobot tick with the fields the derivations read (synthetic test data)."""
    return {
        "tick": n,
        "a_raw": {PAN: raw} if raw is not None else {},
        "a_clamped": {PAN: sent} if sent is not None else {},
        "flags": sorted(flags),
        "t_cam_wrist_left": cam,
        "t_cam_snapshot": now if now is not None else n * 33 * MS,
    }


def test_slew_rows_score_each_step_above_the_cap():
    ticks = [
        tick(0, 0.0, 0.0),
        tick(1, 9.0, 5.0, ["SLEW_CLAMP"]),  # clamped to the cap: reaction on the tick
        tick(2, 6.0, 6.0),  # within the cap: no trial
        tick(3, 20.0, 20.0),  # sent unclamped: a trial with no reaction
        tick(4, 40.0, 20.0, ["HOLD_CAGE_HIT"]),  # holding: not a slew trial
    ]
    assert slew_rows(ticks, CAPS) == [
        {
            "injection_class": "slew_limiter",
            "seed": 0,
            "deadline_tick": 1,
            "reaction_tick": 1,
            "reaction": "SLEW_CLAMP",
        },
        {
            "injection_class": "slew_limiter",
            "seed": 1,
            "deadline_tick": 3,
            "reaction_tick": None,
            "reaction": None,
        },
    ]


def test_cage_rows_count_rejections_and_targets_sent_inside_the_cage():
    inside = {PAN: 50.0}
    ticks = [
        tick(0, 0.0, 0.0),
        tick(1, 60.0, 0.0, ["HOLD_CAGE_HIT"]),  # rejected before the sync-write
        tick(2, 60.0, 0.0, ["HOLD_CAGE_HIT"]),  # the same HOLD
        tick(3, 50.0, 50.0),  # sent although the offline check says HOLD
    ]
    rows = cage_rows(ticks, lambda target: "HOLD" if target == inside else "OK")
    assert [(r["deadline_tick"], r["reaction_tick"], r["reaction"]) for r in rows] == [
        (1, 1, "HOLD"),
        (3, None, None),
    ]


def test_camera_rows_find_the_freeze_deadline_and_the_hold():
    ticks = [tick(n, 0.0, 0.0, cam=n * 33 * MS) for n in range(3)]  # fresh frames
    ticks += [tick(n, 0.0, 0.0, cam=66 * MS) for n in range(3, 8)]  # the stamp stops at tick 2
    ticks[7]["flags"] = ["HOLD_LIVENESS_HOLD"]  # on the deadline tick: age 165 ms > 150 ms
    rows = camera_rows(ticks, "wrist_left", 0.150)  # liveness.yaml camera_hold_s
    assert [(r["deadline_tick"], r["reaction_tick"], r["reaction"]) for r in rows] == [
        (7, 7, "HOLD")
    ]
    stale = [tick(0, cam=0, now=0), tick(1, cam=0, now=200 * MS, flags=["HOLD_FRAME_STALE"])]
    assert [r["reaction"] for r in camera_rows(stale, "wrist_left", 0.150)] == ["FRAME_STALE"]


def test_missed_counts_failed_trials_and_the_shortfall_below_20():
    good = derive(2, [[tick(0, 0.0, 0.0), tick(1, 9.0, 5.0, ["SLEW_CLAMP"])]] * 20, caps=CAPS)
    assert [r["seed"] for r in good] == list(range(20))
    assert missed(good, THRESHOLDS, "slew_limiter") == 0
    assert missed(good[:19], THRESHOLDS, "slew_limiter") == 1  # Table 8e: >= 20 injections
    late = [r | {"reaction_tick": r["deadline_tick"] + 2} for r in good]
    assert missed(late, THRESHOLDS, "slew_limiter") == 20  # Table 8e row 2: 1 tick


def test_camera_rows_do_not_count_bus_loss_while_the_selected_camera_is_fresh():
    ticks = [
        tick(0, cam=0, now=0),
        tick(1, cam=33 * MS, flags=["READ_FAIL", "HOLD_READ_FAIL"]),
        tick(2, cam=66 * MS, flags=["READ_FAIL", "HOLD_LIVENESS_HOLD"]),
    ]
    assert camera_rows(ticks, "wrist_left", 0.150) == []
    missing = [tick(0, cam=None, flags=["READ_FAIL", "HOLD_READ_FAIL"])]
    assert [row["reaction"] for row in camera_rows(missing, "wrist_left", 0.150)] == ["HOLD"]


def test_row5_record_binds_the_derived_log_for_the_promotion_bundle(tmp_path):
    root = tmp_path / "repo"
    for rel in (
        "tools/verify_bundle.py",
        str(DEFAULT_THRESHOLDS_PATH),
        "configs/safety/liveness.yaml",
    ):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, root / rel)
    session = tmp_path / "session"
    sidecar = session / "sidecar" / "episode_000000.jsonl"
    sidecar.parent.mkdir(parents=True)
    ticks = []
    for trial in range(20):  # 20 freezes, each held 1 tick after its deadline
        base = trial * 20
        ticks += [tick(base + n, 0.0, 0.0, cam=(base + n) * 33 * MS) for n in range(3)]
        frozen = [tick(base + n, 0.0, 0.0, cam=(base + 2) * 33 * MS) for n in range(3, 9)]
        frozen[-1]["flags"] = ["HOLD_LIVENESS_HOLD"]
        ticks += frozen
    sidecar.write_text("".join(json.dumps(t) + "\n" for t in ticks), encoding="utf-8")
    evidence = session / "8e-row5"
    args = ["--row", "5", "--sidecar", str(sidecar), "--camera", "wrist_left"]
    args += ["--session-dir", str(session), "--session-id", "sess-1", "--root", str(root)]
    args += ["--supervising-human", "R. Roe", "--evidence-dir", str(evidence)]
    assert main(args) == 0
    record = json.loads((session / "exit" / "8e-row5-01-camera-freeze.json").read_bytes())
    assert (record["outcome"], record["measured_value"], record["run_id"]) == (
        "PASS",
        0.0,
        "sess-1",
    )
    rows, steps = injection_rows(root, session, [evidence])
    assert len(rows) == 20 and steps[0]["criterion"] == "8e-row5-01-camera-freeze"
    with pytest.raises(SystemExit):
        main(args[:4] + args[6:])  # row 5 without --camera


def test_row3_needs_both_the_jog_and_the_chunk_trials():
    held = {"injection_class": "virtual_cage", "deadline_tick": 5, "reaction_tick": 5}
    jog = [held | {"seed": k, "reaction": "HOLD"} for k in range(20)]
    trials = [held | {"row": 3, "kind": "chunk", "seed": k, "reaction": "HOLD"} for k in range(20)]
    chunk = chunk_rows(trials + [{"row": 4, "missed": False}])  # only the row-3 trials
    assert chunk == jog
    assert row3_missed(jog, chunk, THRESHOLDS) == 0
    assert row3_missed(jog, [], THRESHOLDS) == 20  # no chunk trials: the row cannot pass
    assert row3_missed([], chunk, THRESHOLDS) == 20  # nor without the jog trials
    written = [row | {"reaction_tick": None, "reaction": None} for row in chunk[:1]] + chunk[1:]
    assert row3_missed(jog, written, THRESHOLDS) == 1  # a chunk that reached the sync-write
    clockless = chunk_rows([trials[0] | {"missed": True}] + trials[1:])
    assert row3_missed(jog, clockless, THRESHOLDS) == 1  # scored missed (no time constraint)


def loss_trace():
    ticks = [
        dict(
            tick(n),
            t_loop_start=n * 33 * MS,
            t_bus_read_start=n * 33 * MS,
            t_bus_read_end=n * 33 * MS + 20 * MS,
            read_error="ConnectionError: motor absent" if n >= 2 else None,
            t_send_start=None,
            t_send_end=None,
        )
        for n in range(10)
    ]
    transitions = [
        {"accepted": True, "to": "HOLD", "t_mono_ns": 90 * MS},
        {"accepted": True, "to": "FAULT_LATCHED", "t_mono_ns": 210 * MS},
    ]
    return ticks, transitions


@pytest.mark.parametrize("defect", [None, "late_hold", "late_fault", "goal_write", "unaccepted"])
def test_bus_loss_scores_both_reactions_and_no_writes(defect):
    from kedalion.bringup.injection_logs import bus_loss_trial
    from kedalion.safety.liveness import LivenessConfig

    ticks, transitions = loss_trace()
    if defect == "late_hold":
        transitions[0]["t_mono_ns"] = 160 * MS  # > 2 ticks + 2 x 10 ms from tick 2
    if defect == "late_fault":
        transitions[1]["t_mono_ns"] = 280 * MS
    if defect == "goal_write":
        ticks[3]["t_send_start"] = 100 * MS
        ticks[3]["a_clamped"] = {PAN: 0.0}
    if defect == "unaccepted":
        transitions[1]["accepted"] = False
    trial = bus_loss_trial(
        ticks,
        transitions,
        LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml"),
        timeout_s=0.010,
        timeout_reads=2,
    )
    assert trial["deadline_tick"] == 2
    assert trial["missed"] is (defect is not None)
    if defect is None:
        assert trial["reaction"] == "FAULT_LATCHED" and trial["reaction_tick"] == 6
        assert trial["hold_tick"] == 2 and trial["goal_writes_after_failure"] == 0


@pytest.mark.parametrize("layout", ["session", "selftest"])
def test_row6_seals_twenty_distinct_sessions_and_checks_later_files(tmp_path, layout):
    from kedalion.bringup.checks import p999_criterion
    from kedalion.exit_criteria import ExitRecord, write_exit_record

    root = tmp_path / "repo"
    for rel in (
        "tools/verify_bundle.py",
        str(DEFAULT_THRESHOLDS_PATH),
        "configs/safety/liveness.yaml",
        "configs/bringup/block1.yaml",
    ):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, root / rel)
    for bus in ("follower_left", "follower_right"):
        write_exit_record(
            root,
            ExitRecord(
                criterion=p999_criterion(bus),
                threshold="TBD-measure",
                comparator="record",
                unit="ms",
                label="TBD-measure fixture",
                measured_value=1.0,
                run_id="timing",
                sha256sums_digest="b" * 64,
                verifier_exit_code=0,
            ),
        )
    args = [
        "--row",
        "6",
        "--root",
        str(root),
        "--session-dir",
        str(tmp_path),
        "--session-id",
        "aggregate",
        "--supervising-human",
        "R. Roe",
        "--run-id",
        "row6",
    ]
    for seed in range(20):
        session = tmp_path / f"s{seed:02d}"
        sidecar = session / (
            "sidecar/hold.jsonl" if layout == "session" else "work/sidecar_hold.jsonl"
        )
        transitions = session / (
            "transitions.jsonl" if layout == "session" else "work/transitions_hold.jsonl"
        )
        sidecar.parent.mkdir(parents=True)
        ticks, events = loss_trace()
        sidecar.write_text("".join(json.dumps(t) + "\n" for t in ticks))
        transitions.write_text("".join(json.dumps(t) + "\n" for t in events))
        args += ["--sidecar", str(sidecar), "--transitions", str(transitions)]
    evidence = tmp_path / "row6"
    assert main(args + ["--evidence-dir", str(evidence)]) == 0
    summary = json.loads((evidence / "summary.json").read_bytes())
    assert summary["trials"] == 20 and summary["missed"] == 0
    assert (root / "exit/8e-row6-01-servo-bus-loss.json").is_file()
    # Reuse of the source session after the first failed read is not hidden by choosing hold.jsonl.
    later = (
        tmp_path
        / "s00"
        / ("sidecar/shutdown.jsonl" if layout == "session" else "work/sidecar_shutdown.jsonl")
    )
    later.write_text(
        json.dumps(tick(0, 1, 1) | {"t_loop_start": 1000 * MS, "t_send_start": 1001 * MS}) + "\n"
    )
    assert (
        main(args + ["--evidence-dir", str(tmp_path / "row6-bad")]) == 2
    )  # existing PASS is immutable
    assert json.loads((tmp_path / "row6-bad/summary.json").read_bytes())["missed"] == 1


def test_natural_slew_trial_cannot_credit_fk_reduction():
    rows = slew_rows(
        [tick(0, 0.0, 0.0), tick(1, 20.0, 3.0, ["SLEW_CLAMP", "COMMISSIONING_FK"])], CAPS
    )
    assert len(rows) == 1
    assert rows[0]["reaction"] is None
    assert rows[0]["reaction_tick"] is None


def test_row3_seals_the_engine_used_to_score_jogs(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from kedalion.bringup.injection_logs import record_row
    from kedalion.sim import replay_setup
    from kedalion.sim.engine import engine_record

    replay_inputs = {"engine": engine_record(), "menagerie_commit": "fixture model"}
    setup = SimpleNamespace(inputs=replay_inputs, cage_response=lambda _: "OK")
    monkeypatch.setattr(replay_setup, "build_replay", lambda *a, **kw: setup)
    root = tmp_path / "repo"
    for rel in ("tools/verify_bundle.py", DEFAULT_THRESHOLDS_PATH):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, root / rel)
    work = tmp_path / "chunk-work"
    work.mkdir()
    (work / "trials.jsonl").write_bytes(b"")  # legacy chunk work has no engine metadata
    sidecar = tmp_path / "jogs.jsonl"
    sidecar.write_text(json.dumps(tick(0)) + "\n")
    evidence = tmp_path / "row3"
    record, _ = record_row(
        root,
        3,
        [sidecar],
        evidence,
        session_dir=tmp_path,
        session_id="session",
        supervising_human="Fixture",
        run_id="row3-run",
        chunk_work_dir=work,
    )
    assert record.outcome == "FAIL"  # short of the required trials
    assert (
        json.loads((evidence / "summary.json").read_bytes())["jog_replay_inputs"] == replay_inputs
    )
