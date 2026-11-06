"""Pre-connect authorization checks using a sentinel instead of a robot connection."""

import importlib.util
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from kedalion.bringup import evaluation
from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
from tests.unit.bringup.test_evaluation import HW

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def device_module(monkeypatch):
    monkeypatch.setitem(sys.modules, "serial", SimpleNamespace(Serial=None))
    monkeypatch.setitem(sys.modules, "serial.tools", SimpleNamespace(list_ports=None))
    spec = importlib.util.spec_from_file_location(
        "guarded_device_under_test", REPO / "src/kedalion/lerobot_adapters/kedalion_guarded.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("field", "value"),
    [
        (None, None),
        ("expires_at", "2026-12-01T11:00:00Z"),
        ("checkpoint_digest", "e" * 64),
        ("task", "task2"),
        ("ic_set", ["ic-01"]),
        ("supervising_human", "Another human"),
    ],
)
def test_authorization_is_checked_before_connect(
    device_module, monkeypatch, tmp_path, field, value
):
    class FixedTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 1, 12, tzinfo=UTC)

    class ConnectReached(Exception):
        pass

    called = []

    def connect(*args, **kwargs):
        called.append(True)
        raise ConnectReached

    monkeypatch.setattr(evaluation, "datetime", FixedTime)
    monkeypatch.setattr(GuardedRobot, "connect", connect)
    monkeypatch.setattr(device_module, "require_energize", lambda *args, **kwargs: None)
    authorization = dict(HW)
    if field:
        authorization[field] = value
    receipt = {
        "session_id": "sess-1",
        "slot": 0,
        "guards": dict.fromkeys(evaluation.LAUNCHER_GUARDS, True),
        "authorization": authorization,
        "scope": {
            "checkpoint_digest": HW["checkpoint_digest"],
            "task": HW["task"],
            "ic_id": "ic-00",
            "supervising_human": HW["supervising_human"],
        },
    }
    armed = tmp_path / "armed.json"
    armed.write_text(json.dumps(receipt))
    device = object.__new__(device_module.KedalionGuarded)
    device.config = SimpleNamespace(
        mode="AUTONOMOUS",
        armed_guards=str(armed),
        session_id="sess-1",
        supervising_human=HW["supervising_human"],
        checkpoint_sha256=HW["checkpoint_digest"],
    )
    device._preconditions = (tmp_path, HW["supervising_human"], tmp_path, "sess-1")
    if field:
        with pytest.raises(RuntimeError, match="HW_SESSION"):
            device.connect()
        assert called == []
    else:
        with pytest.raises(ConnectReached):
            device.connect()
        assert called == [True]


def test_autonomous_preflight_refuses_an_unmeasured_clamp_warning(device_module):
    from kedalion.safety.config import NotMeasuredError

    with pytest.raises(NotMeasuredError, match="warning_clamped_ticks_in_window"):
        device_module.preflight(REPO, "AUTONOMOUS")


@pytest.mark.parametrize("mode", ["TELEOP", "SHADOW"])
def test_pilot_preflight_does_not_require_tracking_freeze(device_module, monkeypatch, mode):
    # Stop at the next independent preflight check; no hardware is reached.
    from kedalion.lerobot_adapters import guarded_session

    class NextCheck(Exception):
        pass

    def reached(*args):
        raise NextCheck

    monkeypatch.setattr(guarded_session.SessionModes, "from_yaml", reached)
    with pytest.raises(NextCheck):
        device_module.preflight(REPO, mode)


def test_autonomous_requires_tracking_freeze(device_module, monkeypatch):
    from kedalion.lerobot_adapters import guarded_session
    from kedalion.safety.config import NotMeasuredError

    monkeypatch.setattr(guarded_session, "ClampMonitor", lambda *args: None)
    with pytest.raises(NotMeasuredError, match="tracking_error"):
        device_module.preflight(REPO, "AUTONOMOUS")


def test_autonomous_requires_measured_speed_caps(device_module, monkeypatch):
    from kedalion.lerobot_adapters import guarded_session
    from kedalion.safety.config import NotMeasuredError
    from kedalion.safety.limiter import LimitsConfig

    limits = LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml").model_copy(
        update={"tracking_error": {}}
    )
    monkeypatch.setattr(guarded_session, "ClampMonitor", lambda *args: None)
    monkeypatch.setattr(LimitsConfig, "from_yaml", lambda *args: limits)
    with pytest.raises(NotMeasuredError, match="measured_caps"):
        device_module.preflight(REPO, "AUTONOMOUS")
