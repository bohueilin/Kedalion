"""Run on the rig after the Week-0 e-stop rows pass, servo power on, torque never enabled.

KEDALION_SUPERVISING_HUMAN="<name>" \\
    uv run pytest tests/hardware/test_bus_handshake.py -m hardware -v
"""

import os
from pathlib import Path

import pytest

pytestmark = pytest.mark.hardware
REPO = Path(__file__).resolve().parents[2]


def test_each_bus_handshakes_with_torque_off():
    from serial.tools import list_ports

    from kedalion.bringup.gate import require_energize
    from kedalion.bringup.rig import bind_ports, load_port_identities
    from kedalion.lerobot_adapters.feetech_bus import SO101_MOTORS, open_feetech_bus

    require_energize(REPO, os.environ.get("KEDALION_SUPERVISING_HUMAN"))
    ports = bind_ports(
        load_port_identities(REPO / "configs/robots/ports.yaml"), list_ports.comports()
    )
    for port in ports.values():
        bus = open_feetech_bus(port)
        torque = bus.sync_read("Torque_Enable", list(SO101_MOTORS), normalize=False)
        bus.disconnect(disable_torque=False)
        assert set(torque.values()) == {0}
