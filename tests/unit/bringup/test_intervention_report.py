"""Table 7d report over planted, sealed episode summaries and raw rollout logs."""

import json

import pytest

from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.evidence.trace import write_chain
from kedalion.safety.machine import ARMED_GUARDS, READY_GUARDS, SupervisorMachine
from kedalion.safety.states import Event, Owner
from kedalion.stats import wilson_interval


def lines(path, rows):
    path.write_bytes(b"".join(canonical_json_line(row) for row in rows))


def make_log(path, edge, tick_time, stop_time=1000):
    now = [1]
    machine = SupervisorMachine(log_path=path, mono_ns=lambda: now[0])
    guards = dict.fromkeys(ARMED_GUARDS | READY_GUARDS, True)
    for time, event in enumerate([Event.ARM, Event.ARM_AUTO, Event.START_AUTO], 1):
        now[0] = time
        machine.fire(event, Owner.OPERATOR, guards)
    now[0] = tick_time
    event = (
        Event.CLASS_B_FAULT if edge in ("SESSION_END", "TEMP_HI:joint=60") else Event.CLASS_A_FAULT
    )
    machine.fire(
        event,
        Owner.SUPERVISOR,
        reason_code=edge,
        reaction_class="B" if event == Event.CLASS_B_FAULT else "A",
    )
    now[0] = stop_time
    machine.fire(Event.ESTOP_PRESSED, Owner.HARDWARE, reason_code="S1 monitoring contact open")


def fixture(tmp_path, *, wrong=None):
    bundle, launch, sessions = (tmp_path / name for name in ("bundle", "launch", "sessions"))
    folder = bundle / "grading/evaluation"
    folder.mkdir(parents=True)
    (launch / "rollouts").mkdir(parents=True)
    session = sessions / "s-one"
    for sub in ("sidecar", "transitions"):
        (session / sub).mkdir(parents=True)
    schedule, grades, rollouts, sources = [], [], [], []
    for i, (event, t) in enumerate(
        [("CAGE_HIT", 24), ("DEADLINE_MISS:policy missed=3", 24), ("TEMP_HI:joint=60", 24)]
    ):
        alias, ic = "alias-a", f"scene-{i}"
        filename = f"rollout_{i:06d}.jsonl"
        side, transitions = (session / name / filename for name in ("sidecar", "transitions"))
        marks = (
            [["SLEW_CLAMP"], ["SLEW_CLAMP", "HOLD_CAGE_HIT"], ["HOLD_CAGE_HIT"]]
            if i == 0
            else [[], [], ["PINCH_RELEASE"]]
            if i == 1
            else [[], [], []]
        )
        ticks = [
            {
                "tick": k,
                "episode_index": i,
                "phase": "rollout",
                "flags": flags,
                "t_loop_start": 10 + 10 * k,
                "t_bus_read_end": 11 + 10 * k,
                "t_send_end": 15 + 10 * k,
            }
            for k, flags in enumerate(marks)
        ]
        if i == 0 and wrong == "tick_gap":
            ticks[-1]["tick"] += 1
        if i == 0 and wrong == "shutdown":
            ticks[0]["phase"] = "shutdown"
        lines(side, [] if wrong == "empty" and i == 0 else ticks)
        make_log(
            transitions,
            None if wrong == "reason_type" and i == 0 else event,
            36 if wrong == "boundary" and i == 0 else t,
            35 if wrong == "in_slot_estop" and i == 0 else 1000,
        )
        if wrong == "chain" and i == 0:
            transitions.write_bytes(transitions.read_bytes().replace(b"CAGE_HIT", b"CAGE_FUN"))
        slot = {"order": i, "alias": alias, "ic_id": ic}
        schedule.append(slot)
        grade = {
            "order": i,
            "alias": alias,
            "intervened": i == 0,
            "success": True,
            "fault": False,
            "timed_out": False,
            "duration_s": 1.0,
        }
        grades.append(grade)
        row = {
            "episode_ix": i,
            "condition": "ID",
            "alias": alias,
            "ic_id": ic,
            "seed": 1,
            "success": True,
            "duration_s": 1.0,
            "hard_intervention": i == 0,
            "fault_terminated": True,
            "started_at_utc": f"2030-01-01T00:00:0{i}Z",
            "checkpoint_digest": "1" * 64,
            "calibration_hash": "2" * 64,
            "max_motor_temp_c": 45.0,
        }
        if wrong == "grade" and i == 0:
            grade["intervened"] = False
        rollouts.append(row)
        record = slot | {
            "started_at_utc": row["started_at_utc"],
            "session_id": session.name,
            "checkpoint_sha256": row["checkpoint_digest"],
            "sidecar": filename,
            "sidecar_sha256": sha256_hex(side.read_bytes()),
            "transitions": filename,
            "transitions_sha256": sha256_hex(transitions.read_bytes()),
        }
        if i == 0 and wrong == "missing_source":
            record["transitions"] = record["transitions_sha256"] = None
        if i == 0 and wrong == "escape":
            record["session_id"] = "../untrusted"
        recordfile = f"rollouts/slot_{i:03d}.json"
        (launch / recordfile).write_bytes(canonical_json_line(record))
        sources.append(
            {
                "step": "input",
                "block": "evaluation",
                "file": recordfile,
                "sha256": sha256_hex((launch / recordfile).read_bytes()),
            }
        )
        if record["transitions_sha256"]:
            sources.append(
                {
                    "step": "input",
                    "block": "evaluation",
                    "slot": i,
                    "file": f"transitions/{filename}",
                    "sha256": record["transitions_sha256"],
                }
            )
    if wrong == "no_episodes":
        rollouts.clear()
    (folder / "schedule.json").write_bytes(canonical_json_line(schedule))
    lines(folder / "grades.jsonl", grades)
    lines(bundle / "rollouts.jsonl", rollouts)
    (bundle / "session.json").write_bytes(
        canonical_json_line(
            {
                "kind": "SHADOW" if wrong == "kind" else "EVAL_ROLLOUT",
                "session_id": "s-eval",
                "spec_digest": "3" * 64,
                "gate_thresholds_digest": "4" * 64,
                "grading_layout": {
                    "version": 1,
                    "blocks": {"evaluation": "LEGACY_UNSEALED", "aa": "LEGACY_UNSEALED"},
                },
            }
        )
    )
    for tag in ("grades.jsonl", "schedule.json"):
        retained = f"grading/evaluation/{tag}"
        sources.append(
            {
                "step": "retained",
                "block": "evaluation",
                "retained": retained,
                "sha256": "0" * 64
                if wrong == "retained_digest"
                else sha256_hex((bundle / retained).read_bytes()),
            }
        )
    write_chain(bundle / "steps.jsonl", sources)
    write_manifest(bundle)
    write_sha256sums(bundle)
    return bundle, launch, sessions


def test_hard_rate_and_distinct_soft_counts_use_original_rollouts(tmp_path):
    from kedalion.bringup.intervention_report import intervention_report

    report = intervention_report(*fixture(tmp_path))
    assert report["conditions"]["ID"]["hard"] == {
        "k": 1,
        "n": 3,
        "wilson_95": list(wilson_interval(1, 3)),
    }
    soft = report["conditions"]["ID"]["soft"]
    for cause, k in (
        ("CAGE_REJECT", 1),
        ("SLEW_CLAMP", 2),
        ("WATCHDOG_HOLD", 1),
        ("THERMAL_PARK", 1),
        ("PINCH_TRIP", 1),
    ):
        assert soft[cause]["count_on_covered_slots"] == k
        assert soft[cause]["ticks_on_covered_slots"] == 9
        assert soft[cause]["covered_episodes"] == 3
        assert soft[cause]["per_1000_ticks"] == pytest.approx(1000 * k / 9)
    assert report["slots"][1]["graded_hard_intervention"] is False
    assert "SUPERVISOR_HOLD" in report["slots"][1]["observed_hard_causes"]
    assert "ESTOP_PRESS" not in report["slots"][0]["observed_hard_causes"]
    assert report["intervention_tick_ratio"] is None
    assert report["physical_stop_by_cause"] is None


@pytest.mark.parametrize("problem", ["boundary", "missing_source", "empty"])
def test_unavailable_source_or_ambiguous_boundary_never_counts_as_zero(tmp_path, problem):
    from kedalion.bringup.intervention_report import intervention_report

    report = intervention_report(*fixture(tmp_path, wrong=problem))
    cage = report["conditions"]["ID"]["soft"]["CAGE_REJECT"]
    assert cage["per_1000_ticks"] is None
    assert cage["covered_episodes"] == 2
    assert cage["ticks_on_covered_slots"] == 6
    assert report["conditions"]["ID"]["hard"]["n"] == 3
    assert report["slots"][0]["unavailable"]["CAGE_REJECT"]


@pytest.mark.parametrize(
    "problem",
    [
        "retained_digest",
        "reason_type",
        "kind",
        "tick_gap",
        "grade",
        "chain",
        "no_episodes",
        "shutdown",
        "escape",
        "sidecar_changed",
        "launcher_changed",
    ],
)
def test_cli_refuses_wrong_sources_and_preserves_no_partial_output(tmp_path, capsys, problem):
    from kedalion.bringup.intervention_report import main

    bundle, launch, sessions = fixture(tmp_path, wrong=problem)
    if problem == "launcher_changed":
        (launch / "rollouts/slot_001.json").write_text("{}")
    if problem == "sidecar_changed":
        (sessions / "s-one/sidecar/rollout_000000.jsonl").write_text("{}\n")
    assert (
        main(
            [
                "--bundle",
                str(bundle),
                "--evaluation-dir",
                str(launch),
                "--sessions-dir",
                str(sessions),
            ]
        )
        == 2
    )
    assert "REFUSED" in capsys.readouterr().err


def test_cli_reports_in_slot_estop_following_a_supervisor_hold(tmp_path, capsys):
    from kedalion.bringup.intervention_report import main

    bundle, launch, sessions = fixture(tmp_path, wrong="in_slot_estop")
    assert (
        main(
            [
                "--bundle",
                str(bundle),
                "--evaluation-dir",
                str(launch),
                "--sessions-dir",
                str(sessions),
            ]
        )
        == 0
    )
    slot = json.loads(capsys.readouterr().out)["slots"][0]
    assert slot["observed_hard_causes"] == ["ESTOP_PRESS", "SUPERVISOR_HOLD"]
