import shutil
from pathlib import Path

import pytest

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.freeze import RULES, FreezeRefused
from kedalion.bringup.pinch import (
    CRITERION,
    PINCH,
    REGISTERS,
    PinchConfig,
    PinchLatch,
    freeze_grasp,
    grasp_values,
)
from kedalion.safety.config import load_yaml
from kedalion.safety.registers import RegisterManifest

REPO = Path(__file__).resolve().parents[3]
SHIPPED = PinchConfig.from_yaml(REPO / PINCH)
MEASURED = SHIPPED.model_copy(update={"current_raw": 300, "closing_sign": -1})  # synthetic
S = 1_000_000_000  # ns per s
KEY = "left_gripper.pos"
CLOSING = {KEY: 0.0}  # closing lowers the gripper value (sign -1): 10 units beyond 10
AT = {KEY: 10.0}


def current(raw):
    return {"Present_Current": {"left/gripper": raw, "left/shoulder_pan": 50}}


def samples(currents, loads):
    return [
        {
            "Present_Current": {"gripper": c},
            "Present_Load": {"gripper": d},
            "Status": {"gripper": 0},
        }
        for c, d in zip(currents, loads, strict=True)
    ]


def test_shipped_latch_config_cites_s10_and_refuses_until_measured():
    assert (SHIPPED.error_units, SHIPPED.hold_s, SHIPPED.open_units) == (5.0, 0.3, 20.0)
    with pytest.raises(ValueError, match="TBD-measure"):
        PinchLatch(SHIPPED)


def test_latch_needs_the_current_the_closing_error_and_300_ms():
    latch = PinchLatch(MEASURED)
    assert latch.observe(0, current(400), CLOSING, AT) == {}  # the first poll starts the clock
    assert latch.observe(S, current(400), CLOSING, AT) == {KEY: 30.0}  # 10 + 20: opens
    assert latch.observe(2 * S, current(400), CLOSING, AT) == {}  # latched once
    never = PinchLatch(MEASURED)
    for t, raw, goal in (
        (0, 300, 0.0),
        (1, 300, 0.0),
        (2, 400, 20.0),
        (3, 400, 20.0),
        (4, 400, 5.0),
    ):
        assert never.observe(t * S, current(raw), {KEY: goal}, AT) == {}  # at the threshold,
    assert never.observe(5 * S, current(400), {KEY: 5.0}, AT) == {}  # opening, or 5 % only
    restart = PinchLatch(MEASURED)
    restart.observe(0, current(400), CLOSING, AT)
    restart.observe(S, current(200), CLOSING, AT)  # a quiet poll restarts the 300 ms
    assert restart.observe(2 * S, current(400), CLOSING, AT) == {}
    near_open = {KEY: 95.0}  # the opening target stays inside the 0-100 range
    assert restart.observe(3 * S, current(400), CLOSING, near_open) == {KEY: 100.0}
    assert (
        PinchLatch(MEASURED).observe(0, {"Present_Current": "ConnectionError"}, CLOSING, AT) == {}
    )


def test_grasp_values_follow_table_2_addr_28_and_36():
    rules = load_yaml(REPO / RULES)["grasp"]
    ramp = range(1, 201)
    values = grasp_values(samples(ramp, [-2 * k for k in ramp]), rules)
    # nearest-rank p95 of 1..200 is 190: ceil(1.3 x 190) = 247; duty p95 38 %: ceil(49.4) = 50
    assert values == {
        "p95_current_raw": 190,
        "p95_duty_percent": 38.0,
        "current_raw": 247,
        "overload_torque": 50,
    }
    low = grasp_values(samples([50] * 20, [0] * 20), rules)["current_raw"]
    high = grasp_values(samples([400] * 20, [0] * 20), rules)["current_raw"]
    assert (low, high) == (140, 415)  # Table 2 addr 28: bounded [140, 415]
    with pytest.raises(ValueError, match="Overload_Torque 117"):
        grasp_values(samples([100] * 20, [-900] * 20), rules)


@pytest.fixture
def root(tmp_path):
    for rel in ("tools/verify_bundle.py", PINCH, REGISTERS, RULES):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    return tmp_path


def sealed_grasp(root, signs, mutate=None):
    ramp = range(1, 201)
    grasp = {
        "closing_sign": signs,
        "grasps": [
            {
                "arm": arm,
                "object": "replica",
                "trial": 0,
                "samples": samples(ramp, [-2 * k for k in ramp]),
            }
            for arm in ("follower_left", "follower_right")
        ],
    }
    if mutate is not None:
        mutate(grasp)
    evidence = root / "archive" / "grasp"
    seal_measurement(evidence, {"grasp.json": grasp})
    record_measurement(
        root,
        evidence,
        criterion=CRITERION,
        threshold="TBD-measure",
        comparator="record",
        unit="6.5 mA steps",
        label="TBD-measure synthetic test record",
        measured_value=190.0,
        run_id="test-1",
        supervising_human="R. Roe",
    )
    return evidence


def test_freeze_grasp_fills_the_latch_and_the_gripper_registers(root):
    evidence = sealed_grasp(root, {"follower_left": -1, "follower_right": -1})
    entries = freeze_grasp(root, evidence, "R. Roe")
    assert [entry["config"] for entry in entries] == [REGISTERS, PINCH]
    cfg = PinchConfig.from_yaml(root / PINCH)
    assert (cfg.measured(), cfg.config_version) == ((247, -1), "pinch-v0.2.0")
    gripper = RegisterManifest.from_yaml(root / REGISTERS, "follower").expected["gripper"]
    assert (gripper["Protection_Current"], gripper["Overload_Torque"]) == (247, 50)


def test_freeze_grasp_refuses_arms_that_close_in_different_directions(root):
    evidence = sealed_grasp(root, {"follower_left": -1, "follower_right": 1})
    with pytest.raises(FreezeRefused, match="different directions"):
        freeze_grasp(root, evidence, "R. Roe")
    assert PinchConfig.from_yaml(root / PINCH).current_raw == "TBD-measure"


def freeze_outputs(root):
    paths = (PINCH, REGISTERS, "configs/freeze_log.jsonl")
    return {rel: (root / rel).read_bytes() if (root / rel).exists() else None for rel in paths}


@pytest.mark.parametrize("gap", ["missing_arm", "object", "trial", "empty_samples"])
def test_freeze_grasp_refuses_incomplete_bimanual_coverage_without_changes(root, gap):
    def mutate(grasp):
        if gap == "missing_arm":
            grasp["grasps"].pop()
        elif gap == "empty_samples":
            grasp["grasps"][1]["samples"] = []
        else:
            grasp["grasps"][1][gap] = "different" if gap == "object" else 1

    evidence = sealed_grasp(root, {"follower_left": -1, "follower_right": -1}, mutate)
    before = freeze_outputs(root)
    with pytest.raises(FreezeRefused, match="coverage"):
        freeze_grasp(root, evidence, "R. Roe")
    assert freeze_outputs(root) == before


@pytest.mark.parametrize(
    "signs",
    [
        {"follower_left": 0, "follower_right": 0},
        {"follower_left": -1},
        {"follower_left": -1, "follower_right": -1, "leader_left": -1},
    ],
)
def test_freeze_grasp_refuses_invalid_signs_before_either_config_changes(root, signs):
    evidence = sealed_grasp(root, signs)
    before = freeze_outputs(root)
    with pytest.raises(FreezeRefused, match="closing_sign"):
        freeze_grasp(root, evidence, "R. Roe")
    assert freeze_outputs(root) == before
