from pathlib import Path

from kedalion.bringup.selftest import (
    death_trial,
    missed_count,
    relay_trial,
    stall_trial,
    thermal_trial,
)
from kedalion.bringup.supervision import SupervisorConfig
from kedalion.safety.liveness import LivenessConfig
from kedalion.safety.machine import FAULT_CLEARED, READY_GUARDS

REPO = Path(__file__).resolve().parents[3]
LIVENESS = LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml")
CFG = SupervisorConfig.from_yaml(REPO / "configs/safety/supervisor.yaml")
GUARDS = dict.fromkeys(READY_GUARDS | {FAULT_CLEARED}, True)
SLOT = 1_000_000_000 // LIVENESS.loop_hz
MISS = LIVENESS.policy_deadline_miss_ticks
GRACE = round(CFG.policy_grace_s * LIVENESS.loop_hz)
HOLD_STILL = {"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0}
RANGES = {"left_shoulder_pan.pos": (-90.0, 90.0), "left_gripper.pos": (0.0, 100.0)}


def test_row4_and_row7_scoring_rules():
    rule = {"miss_ticks": MISS, "max_latency": 2, "seed": 1, "injection_class": "deadline_watchdog"}
    # request at tick 10 with 12 actions committed: first empty tick 23, deadline 25
    assert not stall_trial(3, 10, 12, [23, 24, 25], [{"tick": 25, "state": "HOLD"}], **rule)[
        "missed"
    ]
    assert stall_trial(3, 10, 12, [23, 24, 25], [{"tick": 24, "state": "HOLD"}], **rule)["missed"]
    assert stall_trial(3, 10, 12, [23, 24, 25], [{"tick": 28, "state": "HOLD"}], **rule)["missed"]
    assert stall_trial(3, 10, 12, [15], [{"tick": 25, "state": "HOLD"}], **rule)["missed"]
    assert not stall_trial(2, 10, 12, [23, 24], [], **rule)["missed"]
    held = [{"tick": 27, "state": "HOLD"}, {"tick": 55, "state": "FAULT_LATCHED"}]
    death = {"miss_ticks": MISS, "max_latency": 2, "seed": 1, "grace_ticks": GRACE}
    assert not death_trial(10, 14, [25], held, **death, torque_on_after=True)["missed"]
    assert death_trial(10, 14, [25], held, **death, torque_on_after=False)["missed"]
    assert death_trial(10, 14, [20], held, **death, torque_on_after=True)["missed"]
    assert missed_count([{"missed": True}, {"missed": False}], minimum=2) == 1
    assert missed_count([{"missed": False}], minimum=20) == 19  # Table 8e: >= 20 per transition
    row4 = [{"missed": False, "stall_ticks": 3}] * 20
    assert missed_count(row4, 20, "stall_ticks", [1, 2, 3, 15]) == 60


def test_row7_rejects_fault_before_configured_grace():
    reactions = [{"tick": 27, "state": "HOLD"}, {"tick": 28, "state": "FAULT_LATCHED"}]
    assert death_trial(
        10,
        14,
        [25],
        reactions,
        miss_ticks=MISS,
        max_latency=2,
        seed=1,
        torque_on_after=True,
        grace_ticks=GRACE,
    )["missed"]


def test_row7_rejects_fault_after_configured_grace_and_latency():
    reactions = [
        {"tick": 27, "state": "HOLD"},
        {"tick": 25 + GRACE + 3, "state": "FAULT_LATCHED"},
    ]
    assert death_trial(
        10,
        14,
        [25],
        reactions,
        miss_ticks=MISS,
        max_latency=2,
        seed=1,
        torque_on_after=True,
        grace_ticks=GRACE,
    )["missed"]


def test_row8_and_row9_scoring_rules():
    assert not relay_trial(0, 11 * 10**9, park_budget_s=10.0, landed_on_pad=True, seed=1)["missed"]
    assert relay_trial(0, 3 * 10**9, park_budget_s=10.0, landed_on_pad=True, seed=1)["missed"]
    parked = [
        {"tick": 5, "state": "PARKING", "reason": "TEMP_HI:left/elbow_flex=28"},
        {"tick": 80, "state": "PARKED", "reason": "AT_REST"},
    ]
    assert not thermal_trial(parked, park_c=27.0, seed=1)["missed"]
    assert thermal_trial(parked[:1], park_c=27.0, seed=1)["missed"]
