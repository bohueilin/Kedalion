import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.freeze import RULES, FreezeRefused
from kedalion.bringup.measure import rest_capture
from kedalion.bringup.rest_pose import CRITERION, LIMITS, freeze_rest, rest_values
from kedalion.evidence.canonical import sha256_hex
from kedalion.hardware.bus import FakeBus
from kedalion.safety.config import load_yaml
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.registers import WritePolicy

REPO = Path(__file__).resolve().parents[3]
RULE = load_yaml(REPO / RULES)["rest"]
MOTORS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]
POLICY = WritePolicy(torque_enable_allowed=frozenset({0, 1, 2}), eeprom_registers=frozenset())
CALIBRATION = {
    m: {"id": i + 1, "drive_mode": 0, "homing_offset": 0, "range_min": 1000, "range_max": 3000}
    for i, m in enumerate(MOTORS)
}
STEP_DEG = 360 / 4095  # Table 1.11: one encoder step


def capture(held=None, dither=1):
    """Synthetic rest capture: resting at raw 2100 (gripper 1200); held samples dither by
    `dither` raw steps; still_min_ticks held samples."""
    rest = dict.fromkeys(MOTORS, 2100) | {"gripper": 1200}
    on = [{m: v + (k % 2) * dither for m, v in rest.items()} for k in range(held or 10000)]
    return {"calibration": CALIBRATION, "off": [rest] * 15, "on": on}


def test_rest_values_from_a_capture():
    values = rest_values({"follower_left": capture()}, 3.0, RULE)
    assert values["rest_pose"]["follower_left"]["shoulder_lift"] == pytest.approx(100 * STEP_DEG)
    assert values["rest_pose"]["follower_left"]["gripper"] == pytest.approx(10.0)
    assert values["rest_tolerance_gripper"] == pytest.approx(3.0 * 4095 / 360 / 2000 * 100)
    assert values["still_max_step_arm_deg"] == pytest.approx(1.5 * STEP_DEG)  # Table 8a S6
    assert values["still_max_step_gripper"] == pytest.approx(1.5 * 100 / 2000)
    still = rest_values({"follower_left": capture(dither=0)}, 3.0, RULE)
    assert still["still_max_step_arm_deg"] == pytest.approx(STEP_DEG)  # one encoder step floor
    with pytest.raises(ValueError, match="9999 held samples < 10000"):
        rest_values({"follower_left": capture(held=9999)}, 3.0, RULE)
    with pytest.raises(ValueError, match="drifts"):
        rest_values({"follower_left": capture(dither=40)}, 3.0, RULE)


def test_rest_capture_reads_with_torque_off_then_holds_in_place():
    bus = FakeBus({"Present_Position": dict.fromkeys(MOTORS, 2100)}, track_goal=True)
    out = rest_capture(bus, POLICY, MOTORS, 2, 3, 0.0, sleep=lambda s: None)
    assert (len(out["off"]), len(out["on"])) == (2, 3)
    assert bus.writes("Torque_Enable") == [dict.fromkeys(MOTORS, 1), dict.fromkeys(MOTORS, 0)]
    assert bus.writes("Goal_Position") == [dict.fromkeys(MOTORS, 2100)] * 4  # hold, then 3 ticks


@pytest.fixture
def root(tmp_path):
    for rel in ("tools/verify_bundle.py", LIMITS, RULES, "configs/robots/rig.yaml"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    (tmp_path / "calibration").mkdir()
    for arm in ("left", "right"):
        (tmp_path / "calibration" / f"kd_follower_{arm}.json").write_text(json.dumps(CALIBRATION))
    return tmp_path


def sealed_capture(root):
    digest = sha256_hex((root / "calibration" / "kd_follower_left.json").read_bytes())
    captures = {
        name: capture() | {"calibration_sha256": digest}
        for name in ("follower_left", "follower_right")
    }
    evidence = root / "archive" / "rest-1"
    seal_measurement(evidence, {"rest.json": captures})
    record_measurement(
        root,
        evidence,
        criterion=CRITERION,
        threshold="TBD-measure",
        comparator="record",
        unit="deg per period",
        label="TBD-measure synthetic test record",
        measured_value=1.5 * STEP_DEG,
        run_id="test-1",
    )
    return evidence


def test_freeze_rest_fills_the_park_values(root):
    evidence = sealed_capture(root)
    entry = freeze_rest(root, evidence, "R. Roe")
    limits = LimitsConfig.from_yaml(root / LIMITS)
    assert entry["version"] == ["limits-v0.1.0", "limits-v0.2.0"]
    assert limits.config_version == "limits-v0.2.0"
    rest = limits.park.rest_for("follower_right", MOTORS)
    assert rest["elbow_flex"] == pytest.approx(100 * STEP_DEG)
    assert limits.park.still_step("left_gripper.pos") == pytest.approx(1.5 * 100 / 2000)
    assert limits.park.tolerance("gripper") == pytest.approx(3.0 * 4095 / 360 / 2000 * 100)


def test_freeze_rest_refuses_after_a_recalibration(root):
    evidence = sealed_capture(root)
    recalibrated = CALIBRATION | {"gripper": CALIBRATION["gripper"] | {"range_max": 2900}}
    (root / "calibration" / "kd_follower_right.json").write_text(json.dumps(recalibrated))
    with pytest.raises(FreezeRefused, match="follower_right: calibration changed"):
        freeze_rest(root, evidence, "R. Roe")
    assert LimitsConfig.from_yaml(root / LIMITS).config_version == "limits-v0.1.0"
