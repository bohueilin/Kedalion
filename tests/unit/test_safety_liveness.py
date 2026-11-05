import math
from pathlib import Path

import pytest
from pydantic import ValidationError

from kedalion.safety.config import load_yaml
from kedalion.safety.liveness import (
    LivenessConfig,
    LivenessMonitor,
    LivenessTick,
    Reaction,
    serial_timeout_s,
)

REPO = Path(__file__).resolve().parents[2]
LIVENESS = REPO / "configs" / "safety" / "liveness.yaml"
CFG = LivenessConfig.from_yaml(LIVENESS)


def feed(ticks: list[LivenessTick]) -> list[Reaction]:
    monitor = LivenessMonitor(CFG)
    return [monitor.observe(t) for t in ticks]


def test_shipped_config_carries_table_5_values() -> None:
    assert (CFG.motor_absent_hold_ticks, CFG.motor_absent_fault_ticks) == (2, 5)
    assert (CFG.camera_skip_inference_s, CFG.camera_hold_s, CFG.camera_fault_s) == (
        0.05,
        0.15,
        1.0,
    )
    assert (
        CFG.overrun_window_s,
        CFG.overrun_max_fraction,
        CFG.overrun_consecutive_hold,
    ) == (5.0, 0.02, 3)


def test_serial_timeout_is_the_floor_or_three_times_p999() -> None:
    assert serial_timeout_s(CFG, 0.002) == pytest.approx(0.010)
    assert serial_timeout_s(CFG, 0.005) == pytest.approx(0.015)


@pytest.mark.parametrize(
    ("age", "reaction"),
    [
        (0.049, Reaction.NONE),
        (0.050, Reaction.SKIP_INFERENCE),
        (0.150, Reaction.SKIP_INFERENCE),
        (0.151, Reaction.HOLD),
        (1.000, Reaction.HOLD),
        (1.001, Reaction.FAULT),
        (math.nan, Reaction.FAULT),
    ],
)
def test_camera_age_bands(age: float, reaction: Reaction) -> None:
    assert feed([LivenessTick(camera_age_s={"wrist_left": age})]) == [reaction]


def test_absent_motor_holds_at_two_ticks_and_faults_at_five() -> None:
    absent = LivenessTick(motors_absent=frozenset({"right_gripper"}))
    assert feed([absent] * 5) == [
        Reaction.NONE,
        Reaction.HOLD,
        Reaction.HOLD,
        Reaction.HOLD,
        Reaction.FAULT,
    ]


def test_a_motor_that_answers_again_resets_its_count() -> None:
    absent = LivenessTick(motors_absent=frozenset({"m"}))
    assert feed([absent, LivenessTick(), absent]) == [Reaction.NONE] * 3


def test_three_consecutive_overruns_hold() -> None:
    late = LivenessTick(overrun=True)
    assert feed([late, late, late]) == [Reaction.NONE, Reaction.NONE, Reaction.HOLD]


def test_more_than_two_percent_of_a_five_second_window_holds() -> None:
    sparse = ([LivenessTick(overrun=True)] + [LivenessTick()] * 9) * 4
    reactions = feed(sparse)
    assert reactions[30] is Reaction.HOLD  # 4th overrun: 4 > 0.02 * 150
    assert set(reactions[:30]) == {Reaction.NONE}


def test_policy_deadline_miss_beyond_two_ticks_holds() -> None:
    assert feed([LivenessTick(policy_stall_ticks=n) for n in (1, 2, 3)]) == [
        Reaction.NONE,
        Reaction.NONE,
        Reaction.HOLD,
    ]


def test_strongest_reaction_wins_and_its_reasons_are_kept() -> None:
    monitor = LivenessMonitor(CFG)
    tick = LivenessTick(camera_age_s={"top": 2.0, "wrist": 0.2}, policy_stall_ticks=9)
    assert monitor.observe(tick) is Reaction.FAULT
    assert monitor.reasons == ("FRAME_STALE:top",)


def test_thresholds_must_be_ordered() -> None:
    data = load_yaml(LIVENESS)
    data["camera_hold_s"] = 0.01
    with pytest.raises(ValidationError, match="skip < hold < fault"):
        LivenessConfig.model_validate(data)
