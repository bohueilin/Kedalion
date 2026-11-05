import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup.freeze import FREEZE_LOG, RULES, FreezeRefused, next_version
from kedalion.bringup.owner_ranges import (
    CRITERION,
    REGISTERS,
    choose,
    freeze_choice,
    main,
    record_choice,
)
from kedalion.exit_criteria import exit_record_path, load_exit_record
from kedalion.safety.config import load_yaml
from kedalion.safety.registers import RegisterManifest

REPO = Path(__file__).resolve().parents[3]
CHOICE = {  # a synthetic owner choice inside every Table 2 range
    "arm_joints": {"Protection_Current": 320, "Protective_Torque": 25, "Overload_Torque": 65},
    "gripper": {"Protection_Time": 30},
}
ARM_JOINTS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll"]


@pytest.fixture
def root(tmp_path):
    for rel in ("tools/verify_bundle.py", REGISTERS, RULES):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    return tmp_path


def test_shipped_ranges_are_table_2s():
    rules = load_yaml(REPO / RULES)["owner_ranges"]
    assert rules == {
        "arm_joints": {
            "Protection_Current": [300, 350],
            "Protective_Torque": [20, 35],
            "Overload_Torque": [60, 70],
        },
        "gripper": {"Protection_Time": [30, 100]},
    }


def test_choose_refuses_a_missing_value_and_one_outside_its_range():
    rules = load_yaml(REPO / RULES)["owner_ranges"]
    assert choose(CHOICE, rules) == CHOICE
    high = {**CHOICE, "arm_joints": {**CHOICE["arm_joints"], "Overload_Torque": 80}}
    with pytest.raises(ValueError, match="Overload_Torque 80 outside Table 2 range 60-70"):
        choose(high, rules)
    with pytest.raises(ValueError, match="gripper Protection_Time: missing owner choice"):
        choose({"arm_joints": CHOICE["arm_joints"]}, rules)


def test_the_recorded_choice_freezes_into_the_follower_manifest(root):
    evidence = root / "archive" / CRITERION
    record, path = record_choice(
        root, CHOICE, owner="O. Wner", evidence_dir=evidence, run_id="block1-owner-ranges-1"
    )
    assert (record.outcome, path) == ("RECORDED", exit_record_path(root, CRITERION))
    assert load_exit_record(path) == record
    before = load_yaml(root / REGISTERS)["config_version"]
    entry = freeze_choice(root, evidence)
    assert (entry["frozen_by"], entry["version"]) == ("O. Wner", [before, next_version(before)])
    assert entry["records"] == {CRITERION: record.sha256sums_digest}
    expected = RegisterManifest.from_yaml(root / REGISTERS, "follower").expected
    for joint in ARM_JOINTS:
        assert {r: expected[joint][r] for r in CHOICE["arm_joints"]} == CHOICE["arm_joints"]
    assert expected["gripper"]["Protection_Time"] == 30
    assert len(entry["values"]) == 16  # 3 registers on 5 arm joints, 1 on the gripper
    log = [json.loads(line) for line in (root / FREEZE_LOG).read_text().splitlines()]
    assert log == [entry]


def test_a_changed_choice_is_refused_before_the_manifest_is_touched(root):
    evidence = root / "archive" / CRITERION
    record_choice(root, CHOICE, owner="O. Wner", evidence_dir=evidence, run_id="block1-owner-1")
    (evidence / "choice.json").write_text("{}\n", encoding="utf-8")
    before = (root / REGISTERS).read_bytes()
    with pytest.raises(FreezeRefused, match="does not verify"):
        freeze_choice(root, evidence)
    assert (root / REGISTERS).read_bytes() == before


def test_the_command_line_refuses_out_of_range_then_records_and_freezes(root, capsys):
    args = ["--protective-torque", "25", "--overload-torque", "65", "--gripper-protection-time"]
    args += ["30", "--owner", "O. Wner", "--run-id", "block1-owner-1", "--root", str(root)]
    evidence = ["--evidence-dir", str(root / "archive" / CRITERION)]
    assert main(["record", "--protection-current", "400", *args, *evidence]) == 2
    assert "Protection_Current 400 outside Table 2 range 300-350" in capsys.readouterr().out
    assert not (root / "archive").exists() and not exit_record_path(root, CRITERION).exists()
    assert main(["record", "--protection-current", "320", *args, *evidence]) == 0
    assert capsys.readouterr().out.startswith("RECORDED ")
    assert main(["freeze", *evidence, "--root", str(root)]) == 0
    assert capsys.readouterr().out.startswith(f"froze {REGISTERS} ")
