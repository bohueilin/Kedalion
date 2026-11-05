"""Early captures retain the installed EEPROM values without commissioning them."""

import importlib
import json
import shutil
import sys
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest

from kedalion.hardware.bus import FakeBus
from kedalion.safety.limiter import clamp_step
from kedalion.safety.registers import RegisterManifest, load_write_policy
from kedalion.safety.units import RawCodec
from tests.unit.bringup.test_torque_caps import CALIBRATION

REPO = Path(__file__).resolve().parents[3]
CONFIG = "configs/safety/registers.yaml"


def installed_bus(config):
    manifest = RegisterManifest.from_yaml(config, "follower")
    policy = load_write_policy(config)
    registers = {}
    for motor, values in manifest.expected.items():
        for register, value in values.items():
            if register in policy.eeprom_registers:
                registers.setdefault(register, {})[motor] = 250 if value == "TBD-measure" else value
    registers["Max_Torque_Limit"]["shoulder_lift"] = 1000
    registers["Protection_Current"]["gripper"] = 251
    return FakeBus(registers)


def test_diff_is_read_only_reports_tbd_and_binds_expected_bytes(capsys):
    from kedalion.bringup.factory_registers import capture_eeprom_diff

    config = REPO / CONFIG
    bus = installed_bus(config)
    report = capture_eeprom_diff(bus, config, "follower_left")
    assert report["role"] == "follower"
    assert report["registers_sha256"] == sha256(config.read_bytes()).hexdigest()
    assert report["config_version"] == "registers-v0.1.0"
    assert report["expected"]["shoulder_lift"]["Max_Torque_Limit"] == 800
    assert report["readback"]["Max_Torque_Limit"]["shoulder_lift"] == 1000
    assert {
        "motor": "shoulder_lift",
        "register": "Max_Torque_Limit",
        "expected": 800,
        "observed": 1000,
        "kind": "changed",
    } in report["mismatches"]
    assert {
        "motor": "gripper",
        "register": "Protection_Current",
        "expected": "TBD-measure",
        "observed": 251,
        "kind": "unmeasured",
    } in report["mismatches"]
    assert all(kind == "read" for kind, _, _ in bus.calls)
    assert "Torque_Limit" not in report["readback"]
    assert all("Torque_Limit" not in values for values in report["expected"].values())
    printed = json.loads(capsys.readouterr().out)
    assert printed == {"arm": "follower_left", "eeprom_mismatches": report["mismatches"]}


def test_diff_propagates_transport_error_without_writes():
    from kedalion.bringup.factory_registers import capture_eeprom_diff

    config = REPO / CONFIG
    bus = installed_bus(config)
    bus.absent.add("gripper")
    with pytest.raises(ConnectionError, match="gripper"):
        capture_eeprom_diff(bus, config, "follower_left")
    assert all(kind == "read" for kind, _, _ in bus.calls)


@pytest.fixture
def capture_root(tmp_path):
    for relative in (
        CONFIG,
        "configs/safety/limits.yaml",
        "configs/safety/liveness.yaml",
        "configs/bringup/freeze_rules.yaml",
        "configs/robots/rig.yaml",
        "tools/verify_bundle.py",
    ):
        destination = tmp_path / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / relative, destination)
    config = tmp_path / CONFIG
    config.write_text(
        config.read_text()
        .replace("Torque_Limit: TBD-measure", "Torque_Limit: 400")
        .replace("Goal_Velocity: TBD-measure", "Goal_Velocity: 341")
    )
    calibration = tmp_path / "calibration"
    calibration.mkdir()
    for arm in ("left", "right"):
        (calibration / f"kd_follower_{arm}.json").write_text(json.dumps(CALIBRATION))
    return tmp_path


@pytest.mark.parametrize("capture", ["hold-load", "tip-force", "payload-gate", "rest", "grasp"])
def test_each_capture_seals_both_follower_diffs_before_capture(
    capture_root, monkeypatch, capsys, capture
):
    monkeypatch.setitem(sys.modules, "serial", SimpleNamespace(Serial=None))
    monkeypatch.setitem(
        sys.modules,
        "serial.tools",
        SimpleNamespace(list_ports=SimpleNamespace(comports=lambda: [])),
    )
    name = {"rest": "rest_hw", "grasp": "grasp_hw"}.get(capture, "torque_hw")
    target = importlib.import_module(f"kedalion.lerobot_adapters.{name}")
    from kedalion.sim import commissioning

    monkeypatch.setattr(commissioning, "build_commissioning_limiter", lambda *args: clamp_step)
    monkeypatch.setattr(target, "require_energize", lambda *args, **kwargs: None)

    @contextmanager
    def beating(root):
        yield SimpleNamespace(feed=lambda: None)

    monkeypatch.setattr(target, "beating", beating)
    monkeypatch.setattr(target, "ask", lambda *args: "10")
    monkeypatch.setattr(target, "fed", lambda _: lambda seconds: None)
    if hasattr(target, "jaw_sign"):
        monkeypatch.setattr(target, "jaw_sign", lambda *args: 1)
    buses = []

    def follower(root, arm):
        bus = installed_bus(root / CONFIG)
        buses.append(bus)
        return (
            SimpleNamespace(disconnect=lambda **kwargs: None),
            bus,
            RawCodec.from_lerobot_calibration(CALIBRATION),
        )

    monkeypatch.setattr(target, "follower", follower)

    def changed_after_start(bus):
        # A later read must not be presented as the pre-capture EEPROM snapshot.
        bus.registers["Protection_Current"]["gripper"] = 999

    if capture in ("hold-load", "payload-gate"):

        def lift(bus, policy, codec, motors, lift_deg, cap, ticks, period_s, **kwargs):
            changed_after_start(bus)
            return {
                "hold_elapsed_s": 60.0,
                "load": [dict.fromkeys(motors, 100)] * ticks,
            }

        monkeypatch.setattr(target, "lift_capture", lift)
    elif capture == "rest":

        def rest(bus, policy, motors, off_ticks, on_ticks, *args, **kwargs):
            changed_after_start(bus)
            sample = dict.fromkeys(motors, 2000)
            return {"off": [sample] * off_ticks, "on": [sample] * on_ticks}

        monkeypatch.setattr(target, "rest_capture", rest)
    else:

        def grip(bus, policy, goal, torque_limit, ticks, *args, **kwargs):
            assert isinstance(kwargs["codec"], RawCodec)
            assert kwargs["cap"] == 5.0
            assert kwargs["clamp"] is clamp_step
            changed_after_start(bus)
            return [
                {
                    "Present_Current": {"gripper": 120},
                    "Present_Load": {"gripper": 100},
                    "Status": {"gripper": 0},
                }
            ] * ticks

        monkeypatch.setattr(target, "grip_capture", grip)
    evidence = capture_root / "capture"
    argv = [
        "--root",
        str(capture_root),
        "--session-dir",
        str(capture_root / "session"),
        "--session-id",
        "fixture-session",
        "--supervising-human",
        "R. Roe",
        "--evidence-dir",
        str(evidence),
        "--run-id",
        "fixture-capture",
    ]
    if name == "torque_hw":
        argv.insert(0, capture)
        if capture in ("hold-load", "payload-gate"):
            argv += ["--lift-deg", "2"]
    elif capture == "grasp":
        argv += ["--object", "fixture", "--trials", "1"]
    assert target.main(argv) == 0
    reports = json.loads((evidence / "factory_registers.json").read_bytes())
    assert set(reports) == {"follower_left", "follower_right"}
    for report in reports.values():
        assert report["readback"]["Protection_Current"]["gripper"] == 251
        assert report["expected"]["gripper"]["Protection_Current"] == "TBD-measure"
        assert report["mismatches"]
    assert "factory_registers.json" in (evidence / "SHA256SUMS").read_text()
    assert "eeprom_mismatches" in capsys.readouterr().out
    policy = load_write_policy(capture_root / CONFIG)
    assert all(not bus.writes(register) for bus in buses for register in policy.eeprom_registers)
