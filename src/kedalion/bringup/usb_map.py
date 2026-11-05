"""Parse `ioreg -p IOUSB -l -w0` into a USB port map (appendix Table 1.26-1.27)."""

from __future__ import annotations

import dataclasses
import re
from dataclasses import dataclass

_ENTRY = re.compile(r"\+-o (?P<name>.+?)@(?P<addr>[0-9a-fA-F]+)\s+<class (?P<cls>[A-Za-z0-9_]+),")
_PROP = re.compile(r'^"(?P<key>[^"]+)" = (?P<value>.*)$')
_DEVICE_CLASSES = ("IOUSBHostDevice", "IOUSBDevice")


@dataclass(frozen=True)
class UsbDevice:
    name: str
    vid: int
    pid: int
    serial: str | None
    location_id: int
    location: str
    link_speed_bps: int | None
    controller: str
    parents: tuple[str, ...]


def location_to_string(location_id: int) -> str:
    """Same rendering as pyserial 3.5 list_ports_osx.location_to_string (lines 218-228)."""
    parts = [f"{location_id >> 24}-"]
    while location_id & 0xF00000:
        if len(parts) > 1:
            parts.append(".")
        parts.append(f"{(location_id >> 20) & 0xF}")
        location_id <<= 4
    return "".join(parts)


def _value(text: str) -> object:
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] == '"':
        return text[1:-1]
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    return text


def _entries(text: str) -> list[dict]:
    entries: list[dict] = []
    for raw in text.splitlines():
        match = _ENTRY.search(raw)
        if match:
            entries.append(
                {
                    "depth": match.start(),
                    "name": match["name"],
                    "addr": match["addr"],
                    "cls": match["cls"],
                    "props": {},
                }
            )
            continue
        prop = _PROP.match(raw.lstrip(" |"))
        if prop and entries:
            entries[-1]["props"][prop["key"]] = _value(prop["value"])
    return entries


def parse_ioreg_usb(text: str) -> list[UsbDevice]:
    devices = []
    stack: list[dict] = []
    for entry in _entries(text):
        while stack and stack[-1]["depth"] >= entry["depth"]:
            stack.pop()
        stack.append(entry)
        props = entry["props"]
        if entry["cls"] not in _DEVICE_CLASSES or "idVendor" not in props:
            continue
        ancestors = stack[:-1]
        controller = next(
            (f"{a['name']}@{a['addr']}" for a in reversed(ancestors) if a["cls"].endswith("XHCI")),
            "unknown",
        )
        parents = tuple(a["name"] for a in ancestors if a["cls"] in _DEVICE_CLASSES)
        location_id = int(props["locationID"])
        devices.append(
            UsbDevice(
                name=entry["name"],
                vid=int(props["idVendor"]),
                pid=int(props["idProduct"]),
                serial=props.get("USB Serial Number"),
                location_id=location_id,
                location=location_to_string(location_id),
                link_speed_bps=props.get("UsbLinkSpeed"),
                controller=controller,
                parents=parents,
            )
        )
    return devices


def appeared(before: list[UsbDevice], after: list[UsbDevice]) -> list[UsbDevice]:
    """Devices present in `after` but not in `before` (plug one adapter, diff, name it)."""
    seen = {(d.vid, d.pid, d.serial, d.location_id) for d in before}
    return [d for d in after if (d.vid, d.pid, d.serial, d.location_id) not in seen]


def devices_to_json(devices: list[UsbDevice]) -> list[dict]:
    return [dataclasses.asdict(d) | {"parents": list(d.parents)} for d in devices]


def devices_from_json(rows: list[dict]) -> list[UsbDevice]:
    return [UsbDevice(**(row | {"parents": tuple(row["parents"])})) for row in rows]
