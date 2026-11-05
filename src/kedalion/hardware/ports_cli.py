"""`kedalion ports list|check`: show USB-serial ports and bind the configured buses.

Reads USB descriptors through pyserial's comports(); it opens no port and sends nothing
to any servo. pyserial comes with the `robot` extra and is imported only when the
command runs, so the core install (CI) imports this module without it.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from kedalion import ports_cli as week0_ports
from kedalion.hardware.ports import load_port_identities, resolve_all

DEFAULT_CONFIG = Path("configs/robots/ports.yaml")


def system_comports() -> list[Any]:
    try:
        from serial.tools import list_ports
    except ModuleNotFoundError as exc:
        raise RuntimeError("pyserial is not installed; run `uv sync --extra robot`") from exc
    return list(list_ports.comports())


def _hex(value: int | None) -> str | None:
    return None if value is None else f"0x{value:04x}"


def _row(port: Any) -> dict[str, Any]:
    return {
        "device": port.device,
        "vid": _hex(port.vid),
        "pid": _hex(port.pid),
        "serial": port.serial_number,
        "location": getattr(port, "location", None),
    }


def run(args: argparse.Namespace) -> int:
    try:
        ports = system_comports()
        if args.ports_command == "list":
            rows = [_row(p) for p in sorted(ports, key=lambda p: p.device)]
            print(json.dumps(rows, indent=2, sort_keys=True))
            return 0
        mapping = resolve_all(load_port_identities(args.config), ports)
    except (
        RuntimeError,
        TypeError,
        ValueError,
    ) as exc:  # PortBindingError, NotMeasuredError
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(mapping, indent=2, sort_keys=True))
    return 0


def add_parser(subparsers: Any) -> None:
    parser = subparsers.add_parser(
        "ports", help="list USB-serial ports or bind the configured buses"
    )
    sub = parser.add_subparsers(dest="ports_command", required=True)
    sub.add_parser("list", help="print every serial port with vid, pid, serial and location")
    check = sub.add_parser("check", help="resolve each configured bus to exactly one device")
    check.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.set_defaults(func=run)
    week0_ports.add_subcommands(sub)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kedalion")
    add_parser(parser.add_subparsers(dest="command", required=True))
    args = parser.parse_args(argv)
    return int(args.func(args))
