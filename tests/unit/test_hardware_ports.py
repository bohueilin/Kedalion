from dataclasses import dataclass
from pathlib import Path

import pytest

from kedalion.hardware.ports import (
    PortBindingError,
    PortIdentity,
    load_port_identities,
    resolve_all,
    resolve_port,
)
from kedalion.safety.config import NotMeasuredError

REPO = Path(__file__).resolve().parents[2]
VID, PID = 0x1A86, 0x55D3  # Table 1.27 values, used here as test data


@dataclass(frozen=True)
class FakePort:
    device: str
    vid: int | None
    pid: int | None
    serial_number: str | None


PORTS = [
    FakePort("/dev/cu.usbmodem5A7A0001", VID, PID, "5A7A000111"),
    FakePort("/dev/cu.usbmodem5A7A0002", VID, PID, "5A7A000222"),
    FakePort("/dev/cu.Bluetooth-Incoming-Port", None, None, None),
]
LEFT = PortIdentity(VID, PID, "5A7A000111")
RIGHT = PortIdentity(VID, PID, "5A7A000222")


def test_unique_match_resolves_to_its_device() -> None:
    assert resolve_port(LEFT, PORTS) == "/dev/cu.usbmodem5A7A0001"


def test_no_match_is_refused() -> None:
    with pytest.raises(PortBindingError, match="found 0"):
        resolve_port(PortIdentity(VID, PID, "NOPE"), PORTS)


def test_two_devices_with_one_identity_are_refused() -> None:
    twins = [*PORTS, FakePort("/dev/cu.usbmodem9", VID, PID, "5A7A000111")]
    with pytest.raises(PortBindingError, match="found 2"):
        resolve_port(LEFT, twins)


def test_wrong_pid_does_not_match() -> None:
    assert not PortIdentity(VID, 0x7523, "5A7A000111").matches(PORTS[0])


def test_adapter_without_serial_cannot_be_bound() -> None:
    with pytest.raises(ValueError, match="unique serial"):
        PortIdentity(VID, PID, "")


def test_resolve_all_maps_each_bus() -> None:
    assert resolve_all({"follower_right": RIGHT, "follower_left": LEFT}, iter(PORTS)) == {
        "follower_left": "/dev/cu.usbmodem5A7A0001",
        "follower_right": "/dev/cu.usbmodem5A7A0002",
    }


def test_two_buses_with_one_identity_are_refused() -> None:
    with pytest.raises(PortBindingError, match="share one identity"):
        resolve_all({"follower_left": LEFT, "leader_left": LEFT}, PORTS)


def test_shipped_ports_config_needs_the_week_0_serials() -> None:
    with pytest.raises(NotMeasuredError, match="follower_left"):
        load_port_identities(REPO / "configs" / "robots" / "ports.yaml")


def test_filled_config_parses_hex_ids(tmp_path: Path) -> None:
    path = tmp_path / "ports.yaml"
    path.write_text(
        "schema_version: 1\nbuses:\n"
        "  follower_left: {vid: 0x1A86, pid: 0x55D3, serial: '5A7A000111'}\n",
        encoding="utf-8",
    )
    assert load_port_identities(path) == {"follower_left": LEFT}


def test_unquoted_numeric_serial_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "ports.yaml"
    path.write_text(
        "schema_version: 1\nbuses:\n  follower_left: {vid: 0x1A86, pid: 0x55D3, serial: 0001}\n",
        encoding="utf-8",
    )
    with pytest.raises(TypeError, match="quote the serial"):
        load_port_identities(path)
