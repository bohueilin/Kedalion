"""Driver regressions using fake observations and clocks; no device access."""

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from kedalion.bringup.gate1_sidecar import BASELINE_S, NS_PER_S, TEMPERATURE

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def driver(monkeypatch):
    monkeypatch.setitem(sys.modules, "serial", SimpleNamespace(Serial=None))
    monkeypatch.setitem(sys.modules, "serial.tools", SimpleNamespace(list_ports=None))
    spec = importlib.util.spec_from_file_location(
        "record_driver_under_test", REPO / "src/kedalion/lerobot_adapters/record_driver.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("current", [41, 50])
def test_episode_refuses_rising_temperature_below_absolute_limit(driver, monkeypatch, current):
    now = BASELINE_S * NS_PER_S
    log = [(0, {TEMPERATURE: {"left/shoulder_pan": 40}})]

    def read():
        values = {TEMPERATURE: {"left/shoulder_pan": current}}
        log.append((now, values))
        return values

    sidecar = SimpleNamespace(telemetry_log=log, read_telemetry=read)
    monkeypatch.setattr(driver.time, "perf_counter_ns", lambda: now)
    with pytest.raises(ValueError, match="thermal baseline.*rising"):
        driver._thermal_baseline(sidecar, 1.0)


@pytest.mark.parametrize("current", [39, 40])
def test_episode_accepts_non_rising_thermal_baseline(driver, monkeypatch, current):
    now = BASELINE_S * NS_PER_S
    log = [(0, {TEMPERATURE: {"left/shoulder_pan": 40}})]

    def read():
        values = {TEMPERATURE: {"left/shoulder_pan": current}}
        log.append((now, values))
        return values

    sidecar = SimpleNamespace(telemetry_log=log, read_telemetry=read)
    monkeypatch.setattr(driver.time, "perf_counter_ns", lambda: now)
    driver._thermal_baseline(sidecar, 1.0)
