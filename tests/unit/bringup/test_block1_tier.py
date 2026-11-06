"""Every powered Block-1 entry refuses before device access when EEM/zone is missing."""

import importlib
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from kedalion.bringup.gate import EnergizeRefused, week0_status
from kedalion.exit_criteria import write_exit_record
from tests.unit.bringup.test_bringup_gate import record

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def args(tmp_path, monkeypatch):
    def forbidden():
        raise AssertionError("device enumeration must not run")

    monkeypatch.setitem(sys.modules, "serial", SimpleNamespace(Serial=None))
    monkeypatch.setitem(
        sys.modules, "serial.tools", SimpleNamespace(list_ports=SimpleNamespace(comports=forbidden))
    )
    config = tmp_path / "configs/gates/week0.yaml"
    config.parent.mkdir(parents=True)
    shutil.copy(REPO / "configs/gates/week0.yaml", config)
    for row in week0_status(tmp_path)[1]:
        write_exit_record(tmp_path, record(row.criterion, 0.0))
    session = tmp_path / "session"
    write_exit_record(
        session, record("S2-01-estop-session", 0.0, run_id="s1", supervising_human="R. Roe")
    )
    return SimpleNamespace(
        root=str(tmp_path),
        session_dir=str(session),
        session_id="s1",
        supervising_human="R. Roe",
        work_dir=str(tmp_path / "work"),
    )


@pytest.mark.parametrize(
    "module,fn",
    [
        ("block1_hw", "calibrate"),
        ("block1_hw", "commission_write"),
        ("block1_hw", "readback"),
        ("torque_hw", "hold_load"),
        ("torque_hw", "tip_force"),
        ("selftest", "_open"),
        ("selftest", "relay"),
    ],
)
def test_powered_entry_refuses_before_devices(args, module, fn):
    target = importlib.import_module(f"kedalion.lerobot_adapters.{module}")
    with pytest.raises(EnergizeRefused, match="S4-01-exclusion-zone"):
        getattr(target, fn)(args)


@pytest.mark.parametrize("module", ["rest_hw", "grasp_hw", "record_driver"])
def test_powered_cli_refuses_before_devices(args, module):
    target = importlib.import_module(f"kedalion.lerobot_adapters.{module}")
    argv = [
        flag
        for k in ("root", "session_dir", "session_id", "supervising_human")
        for flag in ("--" + k.replace("_", "-"), getattr(args, k))
    ]
    if module == "record_driver":
        argv = [
            "record",
            *argv,
            "--repo-id",
            "local/test",
            "--dataset-root",
            "data/test",
            "--task",
            "fixture",
            "--episodes",
            "1",
        ]
    else:
        argv += ["--evidence-dir", "unused", "--run-id", "unused"]
        if module == "grasp_hw":
            argv += ["--object", "fixture", "--trials", "1"]
    with pytest.raises(EnergizeRefused, match="S4-01-exclusion-zone"):
        target.main(argv)


def test_rollout_connect_requires_block1_before_authorization_or_devices(args):
    target = importlib.import_module("kedalion.lerobot_adapters.kedalion_guarded")
    device = object.__new__(target.KedalionGuarded)
    device._preconditions = (
        Path(args.root),
        args.supervising_human,
        Path(args.session_dir),
        args.session_id,
    )
    with pytest.raises(EnergizeRefused, match="block1-00-eem-freeze"):
        device.connect()


def test_calibration_acceptance_runs_with_armed_heartbeat(args, monkeypatch):
    from contextlib import contextmanager

    target = importlib.import_module("kedalion.lerobot_adapters.block1_hw")
    write_exit_record(
        Path(args.root), record("S4-01-exclusion-zone", 0.0, supervising_human="R. Roe")
    )
    args.bus = "follower_left"
    events = []

    @contextmanager
    def paused():
        events.append("paused")
        yield
        events.append("resumed")

    @contextmanager
    def beating(root):
        events.append("armed heartbeat")
        yield SimpleNamespace(paused=paused)
        events.append("HB STOP")

    monkeypatch.setattr(target, "beating", beating, raising=False)
    monkeypatch.setattr(target, "RigConfig", SimpleNamespace(from_yaml=lambda _: None))
    monkeypatch.setattr(target, "arm_ids", lambda _: {"follower_left": ("robot", "fixture")})
    monkeypatch.setattr(target, "_port", lambda *args: "fixture-port")

    def run(*args, **kwargs):
        assert events == ["armed heartbeat", "paused"]
        events.append("calibration")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(target.subprocess, "run", run)
    assert target.calibrate(args) == 0
    assert events[-2:] == ["resumed", "HB STOP"]


def test_payload_acceptance_uses_configured_ram_ceiling_before_eem(args, monkeypatch):
    from contextlib import contextmanager

    from kedalion.hardware.bus import FakeBus
    from kedalion.safety.limiter import clamp_step
    from kedalion.safety.registers import RegisterManifest, load_write_policy
    from kedalion.safety.units import RawCodec
    from tests.unit.bringup.test_torque_caps import CALIBRATION

    target = importlib.import_module("kedalion.lerobot_adapters.torque_hw")
    from kedalion.sim import commissioning

    for rel in (
        "tools/verify_bundle.py",
        "configs/safety/registers.yaml",
        "configs/safety/limits.yaml",
        "configs/safety/liveness.yaml",
        "configs/bringup/freeze_rules.yaml",
    ):
        path = Path(args.root) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, path)
    write_exit_record(
        Path(args.root), record("S4-01-exclusion-zone", 0.0, supervising_human="R. Roe")
    )
    args.evidence_dir, args.run_id, args.lift_deg = str(Path(args.root) / "payload"), "payload", 2.0

    @contextmanager
    def beating(root):
        yield SimpleNamespace(feed=lambda: None)

    monkeypatch.setattr(target, "beating", beating)
    monkeypatch.setattr(target, "ask", lambda *args: "")
    monkeypatch.setattr(commissioning, "build_commissioning_limiter", lambda *args: clamp_step)
    buses = []

    def follower(root, name):
        manifest_path = root / "configs/safety/registers.yaml"
        manifest = RegisterManifest.from_yaml(manifest_path, "follower")
        eeprom = load_write_policy(manifest_path).eeprom_registers
        installed = {"Max_Torque_Limit": dict.fromkeys(target.MOTORS, 1000)}
        for motor, values in manifest.expected.items():
            for register, value in values.items():
                if register in eeprom and register != "Max_Torque_Limit":
                    installed.setdefault(register, {})[motor] = (
                        250 if value == "TBD-measure" else value
                    )
        bus = FakeBus(installed)
        buses.append(bus)
        return (
            SimpleNamespace(disconnect=lambda **kwargs: None),
            bus,
            RawCodec.from_lerobot_calibration(CALIBRATION),
        )

    monkeypatch.setattr(target, "follower", follower)

    def lift(*a, **kw):
        assert a[6] == 1800 and a[7] == 1 / 30
        assert a[0].registers["Torque_Limit"]["shoulder_lift"] == 800
        return {"hold_elapsed_s": 60.0, "load": [{"shoulder_lift": 600}] * 1800}

    monkeypatch.setattr(target, "lift_capture", lift)
    assert target.payload_gate(args) == 0
    assert (Path(args.root) / "exit/block1-00b-payload-gate.json").is_file()
    assert all(not bus.writes("Max_Torque_Limit") for bus in buses)


@pytest.mark.parametrize(
    "module,fn",
    [
        ("block1_hw", "commission_write"),
        ("block1_hw", "readback"),
        ("torque_hw", "hold_load"),
        ("torque_hw", "tip_force"),
        ("selftest", "_open"),
        ("selftest", "relay"),
    ],
)
def test_block1_eem_tier_cannot_be_masked_by_missing_zone(args, module, fn):
    write_exit_record(
        Path(args.root), record("S4-01-exclusion-zone", 0.0, supervising_human="R. Roe")
    )
    target = importlib.import_module(f"kedalion.lerobot_adapters.{module}")
    with pytest.raises(EnergizeRefused, match="block1-00-eem-freeze"):
        getattr(target, fn)(args)


@pytest.mark.parametrize("module", ["rest_hw", "grasp_hw", "record_driver"])
def test_block1_cli_eem_tier_with_zone_and_session_estop(args, module):
    write_exit_record(
        Path(args.root), record("S4-01-exclusion-zone", 0.0, supervising_human="R. Roe")
    )
    target = importlib.import_module(f"kedalion.lerobot_adapters.{module}")
    argv = [
        flag
        for k in ("root", "session_dir", "session_id", "supervising_human")
        for flag in ("--" + k.replace("_", "-"), getattr(args, k))
    ]
    if module == "record_driver":
        argv = [
            "record",
            *argv,
            "--repo-id",
            "local/test",
            "--dataset-root",
            "data/test",
            "--task",
            "fixture",
            "--episodes",
            "1",
        ]
    else:
        argv += ["--evidence-dir", "unused", "--run-id", "unused"]
        if module == "grasp_hw":
            argv += ["--object", "fixture", "--trials", "1"]
    with pytest.raises(EnergizeRefused, match="block1-00-eem-freeze"):
        target.main(argv)


@pytest.mark.parametrize(
    "module,fn",
    [("block1_hw", "calibrate"), ("torque_hw", "payload_gate"), ("block1_hw", "joint_map")],
)
def test_acceptance_commands_pass_pre_eem_gate(args, monkeypatch, module, fn):
    from kedalion.bringup.gate import require_energize

    write_exit_record(
        Path(args.root), record("S4-01-exclusion-zone", 0.0, supervising_human="R. Roe")
    )
    target = importlib.import_module(f"kedalion.lerobot_adapters.{module}")

    class GatePassed(Exception):
        pass

    def gate(*a, **kw):
        require_energize(*a, **kw)
        raise GatePassed

    if fn == "joint_map":
        args.bus, args.measurements = "follower_left", "owner-measurements.json"
        monkeypatch.setattr(
            "kedalion.bringup.joint_map.owner_measurements", lambda *args: ({"poses": []}, {})
        )
    monkeypatch.setattr(target, "require_energize", gate)
    with pytest.raises(GatePassed):
        getattr(target, fn)(args)
