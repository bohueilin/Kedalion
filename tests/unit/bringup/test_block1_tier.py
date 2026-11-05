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
