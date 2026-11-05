from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from kedalion.bringup.rig import (
    NotMeasured,
    RigConfig,
    bind_ports,
    configured_present,
    load_port_identities,
)
from kedalion.bringup.usb_map import parse_ioreg_usb
from kedalion.hardware.ports import PortBindingError

HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
SAMPLE = (HERE.parents[2] / "fixtures/bringup/ioreg_sample.txt").read_text()


def measured_ports(tmp_path):
    data = yaml.safe_load((REPO / "configs/robots/ports.yaml").read_text())
    for k, name in enumerate(data["buses"]):
        data["buses"][name]["serial"] = f"5A46A0000{k + 1}"
    path = tmp_path / "ports.yaml"
    path.write_text(yaml.safe_dump(data))
    return path


def port(device, serial):
    return SimpleNamespace(device=device, vid=0x1A86, pid=0x55D3, serial_number=serial)


def test_committed_configs_are_tbd_until_week0():
    with pytest.raises(NotMeasured, match="follower_left"):
        load_port_identities(REPO / "configs/robots/ports.yaml")
    with pytest.raises(NotMeasured, match="camera index_or_path"):
        RigConfig.from_yaml(REPO / "configs/robots/rig.yaml")
    assert len(RigConfig.from_yaml(REPO / "configs/robots/rig.yaml", allow_tbd=True).cameras) == 3


def test_bind_ports_resolves_each_bus_once(tmp_path):
    ids = load_port_identities(measured_ports(tmp_path))
    ports = [port(f"/dev/cu.usbmodem{k}1", f"5A46A0000{k}") for k in range(1, 5)]
    assert bind_ports(ids, ports)["leader_right"] == "/dev/cu.usbmodem41"
    with pytest.raises(PortBindingError):
        bind_ports(ids, ports[:3])


def test_configured_present_reads_the_usb_map(tmp_path):
    ids = load_port_identities(measured_ports(tmp_path))
    assert configured_present(parse_ioreg_usb(SAMPLE), ids) == ["follower_left", "follower_right"]


def test_supervisor_owned_followers_do_not_disable_torque_on_disconnect():
    rig = RigConfig.from_yaml(REPO / "configs/robots/rig.yaml", allow_tbd=True)
    assert rig.follower_disable_torque_on_disconnect is False
