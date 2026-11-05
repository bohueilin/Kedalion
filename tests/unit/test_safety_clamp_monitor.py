from pathlib import Path

import pytest

from kedalion.safety.clamp_monitor import ClampMonitor
from kedalion.safety.config import NotMeasuredError
from kedalion.safety.limiter import ClampMonitorConfig, LimitsConfig
from kedalion.safety.states import Event

REPO = Path(__file__).resolve().parents[2]
SHIPPED = LimitsConfig.from_yaml(REPO / "configs" / "safety" / "limits.yaml")
# Test-only warning threshold; the shipped value stays TBD-measure.
CFG = SHIPPED.clamp_monitor.model_copy(update={"warning_clamped_ticks_in_window": 3})
HZ = SHIPPED.loop_hz  # 30 -> a 30-tick window


def run(monitor: ClampMonitor, pattern: list[tuple[bool, float]]) -> list[Event | None]:
    return [monitor.observe({"a"} if hit else set(), gap) for hit, gap in pattern]


def test_shipped_config_refuses_to_build_a_monitor() -> None:
    with pytest.raises(NotMeasuredError, match="warning_clamped_ticks_in_window"):
        ClampMonitor(SHIPPED.clamp_monitor, HZ)


def test_warning_fires_once_then_clears_when_the_window_empties() -> None:
    m = ClampMonitor(CFG, HZ)
    events = run(m, [(True, 1.0), (False, 0.0)] * 3)
    assert events == [None, None, None, None, Event.CLAMP_COUNTER, None]
    events = run(m, [(False, 0.0)] * 30)
    assert events.count(Event.COUNTER_CLEAR) == 1
    assert events[-1] is None


def test_ten_consecutive_clamps_with_a_growing_gap_saturate() -> None:
    m = ClampMonitor(CFG, HZ)
    events = run(m, [(True, 1.0 + 0.1 * i) for i in range(10)])
    assert events[-1] is Event.CLAMP_SATURATED
    assert Event.CLAMP_SATURATED not in events[:-1]


def test_ten_consecutive_clamps_with_a_shrinking_gap_do_not_saturate() -> None:
    m = ClampMonitor(CFG, HZ)
    events = run(m, [(True, 5.0 - 0.1 * i) for i in range(10)])
    assert Event.CLAMP_SATURATED not in events


def test_more_than_half_of_a_one_second_window_saturates() -> None:
    m = ClampMonitor(CFG, HZ)
    pattern = [(True, 5.0), (True, 4.0), (False, 0.0)] * 8
    events = run(m, pattern)
    assert events[-1] is Event.CLAMP_SATURATED  # 16 of the last 24 ticks > 0.5 * 30
    assert Event.CLAMP_SATURATED not in events[:-2]


def test_reset_clears_window_and_warning() -> None:
    m = ClampMonitor(CFG, HZ)
    run(m, [(True, 1.0)] * 3)
    m.reset()
    assert run(m, [(False, 0.0)]) == [None]


def test_config_rejects_a_fraction_outside_zero_one() -> None:
    with pytest.raises(ValueError):
        ClampMonitorConfig(
            saturation_consecutive_ticks=10,
            saturation_window_s=1.0,
            saturation_window_fraction=1.5,
            warning_clamped_ticks_in_window=3,
        )


def test_unmeasured_warning_can_be_disabled_without_disabling_saturation():
    monitor = ClampMonitor(SHIPPED.clamp_monitor, HZ, warning=False)
    events = run(monitor, [(True, 5.0), (True, 4.0), (False, 0.0)] * 8)
    assert Event.CLAMP_COUNTER not in events
    assert events[-1] is Event.CLAMP_SATURATED
