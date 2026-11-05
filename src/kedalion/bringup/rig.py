"""Rig and port-identity configuration (configs/robots/rig.yaml, configs/robots/ports.yaml)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict

from kedalion.bringup.usb_map import UsbDevice
from kedalion.hardware.ports import PortBindingError, PortIdentity, resolve_port

TBD = "TBD-measure"
BUS_NAMES = ("follower_left", "follower_right", "leader_left", "leader_right")


class NotMeasured(ValueError):
    """A configuration value is still TBD-measure."""


class CameraSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str
    index_or_path: int | str
    width: int
    height: int
    fps: int
    fourcc: str


class RigConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal[1]
    robot_id: str
    teleop_id: str
    use_degrees: bool
    follower_disable_torque_on_disconnect: bool
    cameras: tuple[CameraSpec, ...]

    @classmethod
    def from_yaml(cls, path: Path, allow_tbd: bool = False) -> RigConfig:
        rig = cls.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))
        missing = [c.name for c in rig.cameras if c.index_or_path == TBD]
        if missing and not allow_tbd:
            raise NotMeasured(f"{path}: camera index_or_path TBD-measure for {missing}")
        return rig


def load_port_identities(
    path: Path, section: str = "buses", allow_tbd: bool = False
) -> dict[str, PortIdentity]:
    entries: Mapping[str, Mapping[str, Any]] = yaml.safe_load(
        Path(path).read_text(encoding="utf-8")
    )[section]
    missing = [name for name, e in entries.items() if TBD in (e["vid"], e["pid"], e["serial"])]
    if missing and not allow_tbd:
        raise NotMeasured(f"{path}: {section} still TBD-measure: {missing}")
    return {
        name: PortIdentity(vid=e["vid"], pid=e["pid"], serial=e["serial"])
        for name, e in entries.items()
    }


def bind_ports(identities: Mapping[str, PortIdentity], comports: Iterable[Any]) -> dict[str, str]:
    """Resolve every bus to exactly one /dev/cu.* node; refuse duplicates (Table 1.27)."""
    ports = list(comports)
    bound = {name: resolve_port(identity, ports) for name, identity in identities.items()}
    if len(set(bound.values())) != len(bound):
        raise PortBindingError(f"two buses resolved to one device: {bound}")
    return bound


def configured_present(
    devices: Iterable[UsbDevice], identities: Mapping[str, PortIdentity]
) -> list[str]:
    """Names of configured buses whose (vid, pid, serial) appears in the ioreg USB map."""
    seen = {(d.vid, d.pid, d.serial) for d in devices}
    return [n for n, i in identities.items() if (i.vid, i.pid, i.serial) in seen]
