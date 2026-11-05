"""Bind each servo bus to its USB-serial adapter by (vid, pid, serial) (appendix Table 1.27).

Pure: callers pass the comports() list (pyserial ListPortInfo or any object with
device, vid, pid and serial_number). On macOS, device is the /dev/cu.* callout node
(pyserial 3.5 serial/tools/list_ports_osx.py:270). Adapters without a unique serial
cannot be bound and are refused.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kedalion.safety.config import TBD, NotMeasuredError, load_yaml


class PortBindingError(RuntimeError):
    """Zero or several ports match one identity, or two buses share an identity."""


@dataclass(frozen=True)
class PortIdentity:
    vid: int
    pid: int
    serial: str

    def __post_init__(self) -> None:
        if not self.serial:
            raise ValueError("serial must be non-empty: bind only adapters with a unique serial")

    def matches(self, port: Any) -> bool:
        return (port.vid, port.pid, port.serial_number) == (
            self.vid,
            self.pid,
            self.serial,
        )

    def describe(self) -> str:
        return f"vid=0x{self.vid:04x} pid=0x{self.pid:04x} serial={self.serial}"


def resolve_port(expected: PortIdentity, comports: Iterable[Any]) -> str:
    devices = sorted({port.device for port in comports if expected.matches(port)})
    if len(devices) != 1:
        raise PortBindingError(
            f"expected exactly one port for {expected.describe()}, found {len(devices)}: {devices}"
        )
    return devices[0]


def resolve_all(expected: Mapping[str, PortIdentity], comports: Iterable[Any]) -> dict[str, str]:
    if len(set(expected.values())) != len(expected):
        raise PortBindingError("two buses share one identity")
    ports = list(comports)
    return {name: resolve_port(identity, ports) for name, identity in sorted(expected.items())}


def load_port_identities(path: Path) -> dict[str, PortIdentity]:
    identities = {}
    for name, spec in load_yaml(path)["buses"].items():
        if TBD in (spec["vid"], spec["pid"], spec["serial"]):
            raise NotMeasuredError(
                f"{name}: vid, pid or serial is TBD-measure (Week-0 serial binding)"
            )
        if not isinstance(spec["serial"], str):
            raise TypeError(f"{name}: quote the serial so YAML keeps it a string (0001 != 1)")
        identities[name] = PortIdentity(int(spec["vid"]), int(spec["pid"]), spec["serial"])
    return identities
