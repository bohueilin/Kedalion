"""The e-stop MCU command line refuses before it imports pyserial or opens a port."""

import shutil
from pathlib import Path

import pytest

from kedalion.hardware.mcu import main

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def root(tmp_path):
    (tmp_path / "configs" / "gates").mkdir(parents=True)
    shutil.copy(REPO / "configs/gates/week0.yaml", tmp_path / "configs/gates/week0.yaml")
    return tmp_path


@pytest.mark.parametrize("human", ["", " "])
def test_the_arm_command_refuses_before_it_opens_the_port(root, capsys, human):
    assert main(["arm", "--supervising-human", human, "--root", str(root)]) == 2
    assert capsys.readouterr().out.splitlines() == [
        "REFUSED no supervising human named (S11)",
        "REFUSED week0-18-hb-relay-checks: MISSING",
        "REFUSED week0-19-hb-relay-timeout: MISSING",
    ]


def test_the_bench_refuses_an_instrument_without_its_resolution(root, capsys):
    argv = ["bench", "--instrument", "scope", "--attach", "scope.png", "--root", str(root)]
    with pytest.raises(SystemExit) as stop:
        main([*argv, "--evidence-dir", str(root / "e"), "--run-id", "week0-hb-1"])
    assert stop.value.code == 2
    assert "--instrument scope needs --sample-ms" in capsys.readouterr().err


def test_arm_command_refuses_an_unconfirmed_reply_with_existing_hold_timeout(monkeypatch, capsys):
    import sys
    from types import SimpleNamespace

    from kedalion.bringup import hb_relay
    from kedalion.hardware import mcu
    from kedalion.safety.limiter import LimitsConfig

    bound = LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml").hold.max_s
    monkeypatch.setattr(hb_relay, "arm_refusals", lambda *a: [])
    monkeypatch.setattr(mcu, "_port", lambda _: "fake")

    class SilentSerial:
        def __init__(self, port, timeout=None):
            assert port == "fake" and timeout == bound
            self.timeout = timeout

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def write(self, line):
            assert line == b"ARM\n"

        def readline(self):
            return b""

    monkeypatch.setitem(sys.modules, "serial", SimpleNamespace(Serial=SilentSerial))
    assert main(["arm", "--supervising-human", "operator", "--root", str(REPO)]) == 1
    output = capsys.readouterr().out
    assert "unconfirmed" in output and "press the ARM button" not in output
