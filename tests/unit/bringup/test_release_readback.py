"""A returned bimanual release requires six zero-valued registers on each fake follower."""

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from kedalion.lerobot_adapters.feetech_bus import SO101_MOTORS
from kedalion.safety.states import State
from kedalion.safety.stop_actions import TorqueOffRefused


@pytest.fixture
def releaser(monkeypatch):
    # The locked CPU environment has no serial devices or pyserial.
    monkeypatch.setitem(sys.modules, "serial.tools", SimpleNamespace(list_ports=None))
    source = (
        Path(__file__).resolve().parents[3] / "src/kedalion/lerobot_adapters/guarded_session.py"
    )
    spec = importlib.util.spec_from_file_location("guarded_session_readback_test", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.releaser


class ArmBus:
    def __init__(self, name, calls, fault=None):
        self.name = name
        self.calls = calls
        self.fault = fault
        self.torque = dict.fromkeys(SO101_MOTORS, 1)

    def sync_write(self, register, values, *, normalize):
        assert register == "Torque_Enable" and normalize is False
        assert values == dict.fromkeys(SO101_MOTORS, 0)
        self.calls.append(("write", self.name))
        if self.fault == "write":
            raise ConnectionError("lost write")
        self.torque.update(values)
        if self.fault == "stuck":
            self.torque["gripper"] = 1

    def sync_read(self, register, motors, *, normalize):
        assert register == "Torque_Enable" and normalize is False
        assert set(motors) == set(SO101_MOTORS) and len(motors) == 6
        self.calls.append(("read", self.name))
        if self.fault == "read":
            raise ConnectionError("lost read")
        result = dict(self.torque)
        if self.fault == "missing":
            del result["gripper"]
        if self.fault == "extra":
            result["other_motor"] = 0
        return result


def make_robot(calls, left_fault=None, right_fault=None):
    return SimpleNamespace(
        left_arm=SimpleNamespace(bus=ArmBus("left", calls, left_fault)),
        right_arm=SimpleNamespace(bus=ArmBus("right", calls, right_fault)),
    )


def test_both_disable_commands_precede_exact_register_readback(releaser):
    calls = []
    releaser(make_robot(calls))(State.PARKED)
    assert calls == [("write", "left"), ("write", "right"), ("read", "left"), ("read", "right")]


@pytest.mark.parametrize("fault", ["stuck", "missing", "extra", "write", "read"])
@pytest.mark.parametrize("arm", ["left", "right"])
def test_no_release_confirmation_on_bad_register_or_transport(releaser, fault, arm):
    calls = []
    robot = make_robot(calls, **{arm + "_fault": fault})
    with pytest.raises(RuntimeError, match="follower_" + arm):
        releaser(robot)(State.PARKED)
    assert calls[:2] == [("write", "left"), ("write", "right")]


def test_no_callback_confirmation_if_both_follower_buses_are_missing(releaser):
    with pytest.raises(RuntimeError, match="follower"):
        releaser(SimpleNamespace())(State.PARKED)


def test_non_release_state_cannot_write_or_read_either_arm(releaser):
    calls = []
    with pytest.raises(TorqueOffRefused):
        releaser(make_robot(calls))(State.HOLD)
    assert calls == []
