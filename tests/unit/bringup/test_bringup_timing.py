from pathlib import Path

import pytest
import yaml

from kedalion.bringup.config import Week0Config
from kedalion.bringup.timing import loop_report, percentile, summarize
from kedalion.safety.liveness import LivenessConfig, serial_timeout_s

REPO = Path(__file__).resolve().parents[3]
PERIOD_NS = 33_333_333


def test_config_loads_with_cited_values():
    cfg = Week0Config.from_yaml(REPO / "configs/bringup/week0.yaml")
    assert cfg.estop.max_unreadable_ms == 100.0
    assert cfg.soak.period_p99_ms_max == 40.0
    assert cfg.bus.bench_cycles == 10000


def test_nearest_rank_percentiles():
    values = list(range(1, 101))
    assert percentile(values, 50) == 50
    assert percentile(values, 99) == 99
    assert percentile(values, 99.9) == 100
    assert summarize([3.0, 1.0, 2.0]) == summarize([1.0, 2.0, 3.0])
    with pytest.raises(ValueError):
        percentile([], 50)
    with pytest.raises(ValueError):
        percentile([1.0], 0)


def test_serial_timeout_rule_lives_only_in_g5_liveness():
    bus = yaml.safe_load((REPO / "configs/bringup/week0.yaml").read_text(encoding="utf-8"))["bus"]
    assert not {"serial_timeout_floor_ms", "serial_timeout_factor"} & set(bus)
    live = LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml")
    assert serial_timeout_s(live, 0.0012) == pytest.approx(0.010)
    assert serial_timeout_s(live, 0.005) == pytest.approx(0.015)


def make_ticks():
    ticks = []
    for k in range(10):
        scheduled = k * PERIOD_NS
        start = scheduled + 1_000_000  # 1 ms late
        work_end = start + (40_000_000 if k == 4 else 2_000_000)  # tick 4 overruns
        ticks.append(
            {
                "t_scheduled": scheduled,
                "t_loop_start": start,
                "t_work_end": work_end,
                "t_cam_wrist_left": start - 20_000_000,
                "t_cam_wrist_right": None if k == 0 else start - 10_000_000,
            }
        )
    return ticks


def test_loop_report():
    report = loop_report(make_ticks(), PERIOD_NS, ["wrist_left", "wrist_right"])
    assert report.n_ticks == 10
    assert report.period_ms.p99 == pytest.approx(33.333333)
    assert report.lateness_ms.p50 == pytest.approx(1.0)
    assert report.overrun_fraction == pytest.approx(0.1)
    assert report.camera_age_ms["wrist_left"].p99 == pytest.approx(20.0)
    assert report.camera_age_ms["wrist_right"].n == 9
