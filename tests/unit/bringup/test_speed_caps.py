"""Task 7.50, planted pilot motions; no measured rig values."""

import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup.freeze import RULES, FreezeRefused
from kedalion.gates.episode_qa import write_sidecar
from kedalion.gates.planted import JOINTS, clean_episode
from kedalion.safety.config import load_yaml
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.states import State

REPO = Path(__file__).resolve().parents[3]
KEYS = [f"{arm}_{joint}" for arm in ("left", "right") for joint in JOINTS]


def pilot(n=10, ticks=1000):
    tick, meta = clean_episode()[0][0], clean_episode()[1]
    out = []
    for episode in range(n):
        series = [
            tick.model_copy(
                update={
                    "a_raw": {k: float((i % 2) + episode * 100) for k in KEYS},
                    "q_follower_deg": dict.fromkeys(KEYS, 0.0),
                }
            )
            for i in range(ticks)
        ]
        out.append((series, meta.model_copy(update={"episode_index": episode})))
    return out


def test_speed_report_kept_only_resets_and_mode_ratios():
    from kedalion.bringup.speed_caps import speed_report
    from kedalion.safety.config import load_yaml

    limits = LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml")
    limits = limits.model_copy(
        update={
            "park": limits.park.model_copy(
                update={
                    "rest_pose": {
                        a: dict.fromkeys(m, 0.0) for a, m in limits.park.rest_pose.items()
                    }
                }
            )
        }
    )
    rules = load_yaml(REPO / RULES)["speed_caps"]
    episodes = pilot(11)
    report = speed_report(
        episodes,
        {str(i): "keep" if i < 10 else "reject" for i in range(11)},
        limits,
        rules,
        {"TELEOP": 1707, "AUTONOMOUS": 1024},
    )
    assert report["ticks"] == 10000 and report["kept"] == list(range(10))
    assert report["caps"]["TELEOP"]["left_elbow_flex"] == 1.5
    assert report["caps"]["AUTONOMOUS"]["left_elbow_flex"] == pytest.approx(0.9)
    assert report["caps"]["PARK"]["left_elbow_flex"] == 1.0
    assert report["caps"]["RECOVERY"]["right_gripper"] == 5.0
    for episodes, match in ((pilot(9), "10"), (pilot(ticks=999), "10000")):
        with pytest.raises(ValueError, match=match):
            speed_report(
                episodes,
                {str(i): "keep" for i in range(10)},
                limits,
                rules,
                {"TELEOP": 1707, "AUTONOMOUS": 1024},
            )


def test_speed_measure_freeze_resolves_all_consumers_and_binds_evidence(tmp_path):
    from kedalion.bringup.limits import caps_for_mode
    from kedalion.bringup.speed_caps import freeze_speed, measure

    for rel in ("tools/verify_bundle.py", RULES, "configs/safety/limits.yaml"):
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, dest)
    import yaml

    limits_path = tmp_path / "configs/safety/limits.yaml"
    data = yaml.safe_load(limits_path.read_bytes())
    data["park"]["rest_pose"] = {
        a: dict.fromkeys(m, 0.0) for a, m in data["park"]["rest_pose"].items()
    }
    limits_path.write_text(yaml.safe_dump(data))
    registers = load_yaml(REPO / "configs/safety/registers.yaml")
    for mode, value in load_yaml(REPO / RULES)["goal_velocity"].items():
        registers["session_modes"][mode]["Goal_Velocity"] = value
    (tmp_path / "configs/safety/registers.yaml").write_text(yaml.safe_dump(registers))
    session = tmp_path / "session"
    for ticks, meta in pilot():
        write_sidecar(session / "gate1" / f"episode_{meta.episode_index:06d}", ticks, meta)
    review = tmp_path / "review.json"
    review.write_text(json.dumps({str(i): "keep" for i in range(10)}))
    evidence = tmp_path / "evidence"
    record, _, report = measure(tmp_path, session, review, evidence, "pilot-1")
    assert record.outcome == "RECORDED"
    entry = freeze_speed(tmp_path, evidence, "Owner")
    limits_path = tmp_path / "configs/safety/limits.yaml"
    limits = LimitsConfig.from_yaml(limits_path)
    assert entry["version"][1] == limits.config_version != report["config_version"]
    assert limits.caps_for(State.TELEOP_RECORD, KEYS) == report["caps"]["TELEOP"]
    runtime = caps_for_mode(limits_path, "AUTONOMOUS", [k + ".pos" for k in KEYS])
    assert runtime["right_elbow_flex.pos"] == pytest.approx(0.9)
    with pytest.raises(FreezeRefused):
        freeze_speed(tmp_path, evidence, "Owner")


@pytest.mark.parametrize("registers_present", [True, False])
def test_tracking_freeze_from_both_holding_captures(tmp_path, registers_present):
    from kedalion.bringup.evidence import record_measurement, seal_measurement
    from kedalion.bringup.speed_caps import freeze_tracking
    from kedalion.bringup.torque_caps import HOLD

    for rel in ("tools/verify_bundle.py", RULES, "configs/safety/limits.yaml"):
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, dest)
    captures = {
        arm: {
            "lifted": dict.fromkeys(JOINTS, 2000),
            "position": [dict.fromkeys(JOINTS, 2000) | {"shoulder_lift": 1990}],
            "calibration": {m: {"range_min": 1000, "range_max": 3000} for m in JOINTS},
        }
        for arm in ("follower_left", "follower_right")
    }
    evidence = tmp_path / "hold"
    seal_measurement(evidence, {"hold_load.json": captures})
    record_measurement(
        tmp_path,
        evidence,
        criterion=HOLD,
        threshold="TBD-measure",
        comparator="record",
        unit="0.1 % duty",
        label="TBD-measure fixture",
        measured_value=100.0,
        run_id="holding",
    )
    from kedalion.bringup.pilot_freeze import measure as measure_pilot

    qa = tmp_path / "configs/gates/episode_qa.yaml"
    qa.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(REPO / "configs/gates/episode_qa.yaml", qa)
    session = tmp_path / "session"
    for ticks, meta in pilot():
        ticks = [
            t.model_copy(
                update={
                    "a_clamped": dict.fromkeys(KEYS, 3.0),
                    "q_follower_deg": dict.fromkeys(KEYS, 1.0),
                }
            )
            for t in ticks
        ]
        write_sidecar(session / "gate1" / f"episode_{meta.episode_index:06d}", ticks, meta)
    review = tmp_path / "review.json"
    review.write_text(json.dumps({str(i): "keep" for i in range(10)}))
    pilot_evidence = tmp_path / "pilot"
    if registers_present:
        registers = session / "registers"
        registers.mkdir()
        registers.joinpath("initial.json").write_text(
            json.dumps(
                {
                    "mode": "TELEOP",
                    "buses": {
                        arm: {
                            "mismatches": [],
                            "readback": {
                                "Acceleration": dict.fromkeys(JOINTS, 254),
                                "Goal_Velocity": dict.fromkeys(JOINTS, 1707),
                            },
                        }
                        for arm in captures
                    },
                }
            )
        )
    measure_pilot(tmp_path, session, review, pilot_evidence, "pilot-1")
    result = tmp_path / "tracking"
    if not registers_present:
        with pytest.raises(ValueError, match="pilot register"):
            freeze_tracking(
                tmp_path,
                result,
                "Owner",
                hold_evidence=evidence,
                pilot_evidence=pilot_evidence,
                run_id="tracking-1",
            )
        assert not result.exists()
        return
    freeze_tracking(
        tmp_path,
        result,
        "Owner",
        hold_evidence=evidence,
        pilot_evidence=pilot_evidence,
        run_id="tracking-1",
    )
    cfg = LimitsConfig.from_yaml(tmp_path / "configs/safety/limits.yaml")
    assert cfg.tracking_error["left_shoulder_pan"] == pytest.approx(1.5 * 2.0)
    assert "right_gripper" not in cfg.tracking_error
    report = json.loads((result / "tracking.json").read_bytes())
    assert report["static"]["left_shoulder_pan"] == 0.0
    assert report["static"]["left_shoulder_lift"] == pytest.approx(10 * 360 / 4095)
    assert "left_shoulder_pan" in report["static_below_step"]
    assert (
        report["pilot_register_profiles"]["TELEOP"]["follower_left"]["Acceleration"]["shoulder_pan"]
        == 254
    )
    assert (
        report["pilot_register_profiles"]["TELEOP"]["follower_right"]["Goal_Velocity"]["wrist_roll"]
        == 1707
    )
    assert report["motion_p999"]["left_shoulder_pan"] == 2.0
    from kedalion.exit_criteria import exit_record_path, load_exit_record

    record = load_exit_record(exit_record_path(tmp_path, "block1-18-tracking-error"))
    assert record.outcome == "RECORDED"
    assert (
        cfg.config_version
        != LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml").config_version
    )


def test_limits_refuse_partial_measured_maps():
    import yaml
    from pydantic import ValidationError

    data = yaml.safe_load((REPO / "configs/safety/limits.yaml").read_text())
    with pytest.raises(ValidationError, match="every arm motor"):
        LimitsConfig.model_validate(data | {"tracking_error": {"left_elbow_flex": 1.0}})
    with pytest.raises(ValidationError, match="every mode"):
        LimitsConfig.model_validate(data | {"measured_caps": {"TELEOP": dict.fromkeys(KEYS, 1.0)}})


def test_tracking_zero_static_error_uses_encoder_floor_and_reports_it():
    from kedalion.bringup.speed_caps import tracking_report
    from kedalion.safety.config import load_yaml

    limits = LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml")
    captures = {
        arm: {
            "lifted": dict.fromkeys(JOINTS, 2000),
            "position": [dict.fromkeys(JOINTS, 2000)],
            "calibration": {m: {"range_min": 1000, "range_max": 3000} for m in JOINTS},
        }
        for arm in limits.park.rest_pose
    }
    episodes = [
        (
            [
                t.model_copy(
                    update={
                        "a_clamped": dict.fromkeys(KEYS, 0.0),
                        "q_follower_deg": dict.fromkeys(KEYS, 0.0),
                    }
                )
                for t in ticks
            ],
            meta,
        )
        for ticks, meta in pilot()
    ]
    report = tracking_report(
        captures,
        episodes,
        {str(i): "keep" for i in range(10)},
        limits,
        load_yaml(REPO / RULES)["speed_caps"],
    )
    arms = sorted(k for k in KEYS if not k.endswith("gripper"))
    assert report["static_below_step"] == arms
    assert report["static"] == dict.fromkeys(arms, 0.0)
    assert report["bounds"] == dict.fromkeys(arms, 360 / 4095)
    captures["follower_left"]["position"] = []
    with pytest.raises(ValueError, match="position samples"):
        tracking_report(
            captures,
            episodes,
            {str(i): "keep" for i in range(10)},
            limits,
            load_yaml(REPO / RULES)["speed_caps"],
        )


def test_tracking_map_contains_arm_joints_only():
    data = LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml").model_dump()
    arms = {k: 1.0 for k in KEYS if not k.endswith("gripper")}
    assert LimitsConfig.model_validate(data | {"tracking_error": arms}).tracking_error == arms
    with pytest.raises(ValueError, match="arm motor"):
        LimitsConfig.model_validate(data | {"tracking_error": dict.fromkeys(KEYS, 1.0)})


def test_speed_freeze_refuses_velocity_ceiling_and_long_park():
    from kedalion.bringup.speed_caps import speed_report
    from kedalion.safety.config import load_yaml

    limits = LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml")
    limits = limits.model_copy(
        update={
            "park": limits.park.model_copy(
                update={
                    "rest_pose": {
                        a: dict.fromkeys(m, 0.0) for a, m in limits.park.rest_pose.items()
                    }
                }
            )
        }
    )
    rules = load_yaml(REPO / RULES)["speed_caps"]
    review = {str(i): "keep" for i in range(10)}
    fast = [
        (
            [t.model_copy(update={"a_raw": {k: v * 6 for k, v in t.a_raw.items()}}) for t in ticks],
            meta,
        )
        for ticks, meta in pilot()
    ]
    with pytest.raises(ValueError, match="Goal_Velocity"):
        speed_report(fast, review, limits, rules, {"TELEOP": 1707, "AUTONOMOUS": 1024})
    far = [
        ([t.model_copy(update={"q_follower_deg": dict.fromkeys(KEYS, 360.0)}) for t in ticks], meta)
        for ticks, meta in pilot()
    ]
    with pytest.raises(ValueError, match="PARK.*timeout"):
        speed_report(far, review, limits, rules, {"TELEOP": 1707, "AUTONOMOUS": 1024})


def test_slow_motor_keeps_shipped_park_and_recovery_caps():
    from kedalion.bringup.speed_caps import speed_report
    from kedalion.safety.config import load_yaml

    limits = LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml")
    limits = limits.model_copy(
        update={
            "park": limits.park.model_copy(
                update={
                    "rest_pose": {
                        a: dict.fromkeys(m, 0.0) for a, m in limits.park.rest_pose.items()
                    }
                }
            )
        }
    )
    episodes = [
        (
            [
                t.model_copy(update={"a_raw": {k: v / 100 for k, v in t.a_raw.items()}})
                for t in ticks
            ],
            m,
        )
        for ticks, m in pilot()
    ]
    report = speed_report(
        episodes,
        {str(i): "keep" for i in range(10)},
        limits,
        load_yaml(REPO / RULES)["speed_caps"],
        {"TELEOP": 1707, "AUTONOMOUS": 1024},
    )
    for mode in ("PARK", "RECOVERY"):
        assert report["caps"][mode]["left_elbow_flex"] == 1.0
        assert report["caps"][mode]["right_gripper"] == 5.0
    assert report["park_worst_s"]["left_elbow_flex"] == limits.park.still_s


def test_speed_cli_returns_refusal_for_unmeasured_velocity(tmp_path, capsys):
    from kedalion.bringup.speed_caps import main

    for rel in (RULES, "configs/safety/limits.yaml", "configs/safety/registers.yaml"):
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, target)
    session = tmp_path / "session"
    for ticks, meta in pilot():
        write_sidecar(session / "gate1" / f"episode_{meta.episode_index:06d}", ticks, meta)
    review = session / "review.json"
    review.write_text(json.dumps({str(i): "keep" for i in range(10)}))
    assert (
        main(
            [
                "measure",
                "--root",
                str(tmp_path),
                "--session-dir",
                str(session),
                "--review",
                str(review),
                "--evidence-dir",
                str(tmp_path / "evidence"),
                "--run-id",
                "missing-velocity",
            ]
        )
        == 2
    )
    assert "Goal_Velocity" in capsys.readouterr().out
    assert not (tmp_path / "evidence").exists()
