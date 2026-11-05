"""`kedalion ports map|bind`: Week-0 USB port map (ioreg) and serial binding (Table 1.26-1.27)."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.rig import configured_present, load_port_identities
from kedalion.bringup.usb_map import (
    appeared,
    devices_from_json,
    devices_to_json,
    parse_ioreg_usb,
)

IOREG = ["ioreg", "-p", "IOUSB", "-l", "-w0"]


def _map(args: argparse.Namespace) -> int:
    root = Path(args.root)
    text = (
        Path(args.ioreg_file).read_text(encoding="utf-8")
        if args.ioreg_file
        else subprocess.run(IOREG, capture_output=True, text=True, check=True).stdout
    )
    devices = parse_ioreg_usb(text)
    if args.diff:
        before = devices_from_json(json.loads(Path(args.diff).read_bytes())["devices"])
        for device in appeared(before, devices):
            print(
                f"NEW {device.vid:04x}:{device.pid:04x} serial={device.serial} "
                f"location={device.location} controller={device.controller}"
            )
    payloads = {"usb_map.json": {"devices": devices_to_json(devices)}}
    if not args.record:
        seal_measurement(Path(args.evidence_dir), payloads)
        print(f"{len(devices)} devices -> {args.evidence_dir}/usb_map.json")
        return 0
    identities = load_port_identities(root / args.ports)
    present = configured_present(devices, identities)
    payloads["usb_map.json"]["configured_present"] = present
    seal_measurement(Path(args.evidence_dir), payloads)
    record, path = record_measurement(
        root,
        Path(args.evidence_dir),
        criterion="week0-10-usb-map",
        threshold=float(len(identities)),
        unit="buses",
        label="doc-stated appendix Table 1.27 (every configured bus present)",
        measured_value=float(len(present)),
        comparator="==",
        run_id=args.run_id,
    )
    print(f"{record.outcome} {path.relative_to(root).as_posix()}")
    return 0


def _bind(args: argparse.Namespace) -> int:
    from kedalion.hardware import serial_binding  # imports pyserial; hardware adapter

    return serial_binding.run(
        Path(args.root), Path(args.root) / args.ports, Path(args.evidence_dir), args.run_id
    )


def add_subcommands(sub: argparse._SubParsersAction) -> None:
    """Add `map` and `bind` to G5's `kedalion ports` sub-parsers (G5 owns `list` and `check`)."""
    m = sub.add_parser("map", help="parse ioreg -p IOUSB into an evidence usb_map.json")
    m.add_argument("--evidence-dir", required=True)
    m.add_argument("--diff", help="earlier usb_map.json: print devices that appeared")
    m.add_argument("--record", action="store_true", help="write exit record week0-10-usb-map")
    m.add_argument("--run-id")
    m.add_argument("--ports", default="configs/robots/ports.yaml")
    m.add_argument("--ioreg-file", help="read saved ioreg output instead of running ioreg")
    m.add_argument("--root", default=".")
    m.set_defaults(func=_map)
    b = sub.add_parser("bind", help="resolve every bus by USB serial; write week0-11")
    b.add_argument("--evidence-dir", required=True)
    b.add_argument("--run-id", required=True)
    b.add_argument("--ports", default="configs/robots/ports.yaml")
    b.add_argument("--root", default=".")
    b.set_defaults(func=_bind)
