"""Run on the rig only: `uv run pytest tests/hardware/test_rig_ports.py -m hardware -v`."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.hardware
REPO = Path(__file__).resolve().parents[2]


def test_every_configured_bus_resolves_by_usb_serial():
    from serial.tools import list_ports

    from kedalion.bringup.rig import bind_ports, load_port_identities

    identities = load_port_identities(REPO / "configs/robots/ports.yaml")
    assert sorted(bind_ports(identities, list_ports.comports())) == sorted(identities)
