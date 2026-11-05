import json
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

from kedalion import cli
from kedalion.hardware import ports_cli

REPO = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class FakePort:
    device: str
    vid: int | None
    pid: int | None
    serial_number: str | None
    location: str | None = None


PORTS = [
    FakePort("/dev/cu.usbmodem5A7A0002", 0x1A86, 0x55D3, "5A7A000222", "1-1.2"),
    FakePort("/dev/cu.debug-console", None, None, None),
]


@pytest.fixture
def fake_ports(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ports_cli, "system_comports", lambda: list(PORTS))


def write_config(tmp_path: Path, serial: str) -> Path:
    path = tmp_path / "ports.yaml"
    path.write_text(
        "schema_version: 1\nbuses:\n"
        f"  follower_left: {{vid: 0x1A86, pid: 0x55D3, serial: '{serial}'}}\n",
        encoding="utf-8",
    )
    return path


@pytest.mark.usefixtures("fake_ports")
def test_list_prints_every_port_sorted_with_hex_ids(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert ports_cli.main(["ports", "list"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert [r["device"] for r in rows] == [
        "/dev/cu.debug-console",
        "/dev/cu.usbmodem5A7A0002",
    ]
    assert rows[1] == {
        "device": "/dev/cu.usbmodem5A7A0002",
        "location": "1-1.2",
        "pid": "0x55d3",
        "serial": "5A7A000222",
        "vid": "0x1a86",
    }


@pytest.mark.usefixtures("fake_ports")
def test_check_prints_the_binding(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config = write_config(tmp_path, "5A7A000222")
    assert ports_cli.main(["ports", "check", "--config", str(config)]) == 0
    assert json.loads(capsys.readouterr().out) == {"follower_left": "/dev/cu.usbmodem5A7A0002"}


@pytest.mark.usefixtures("fake_ports")
def test_check_refuses_a_missing_adapter(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = write_config(tmp_path, "OTHER")
    assert ports_cli.main(["ports", "check", "--config", str(config)]) == 2
    assert "found 0" in capsys.readouterr().err


@pytest.mark.usefixtures("fake_ports")
def test_check_with_the_shipped_config_asks_for_week_0_serials(
    capsys: pytest.CaptureFixture[str],
) -> None:
    shipped = REPO / "configs" / "robots" / "ports.yaml"
    assert ports_cli.main(["ports", "check", "--config", str(shipped)]) == 2
    assert "TBD-measure" in capsys.readouterr().err


def test_missing_pyserial_is_a_clear_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setitem(sys.modules, "serial", None)
    assert ports_cli.main(["ports", "list"]) == 2
    assert "uv sync --extra robot" in capsys.readouterr().err


@pytest.mark.usefixtures("fake_ports")
def test_kedalion_cli_dispatches_ports(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["ports", "list"]) == 0
    assert "/dev/cu.debug-console" in capsys.readouterr().out
