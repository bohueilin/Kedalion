"""Week-0 serial binding against the connected pyserial comports (appendix Table 1.27).

Hardware module: imports pyserial.
"""

from __future__ import annotations

from pathlib import Path

from serial.tools import list_ports

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.rig import bind_ports, load_port_identities
from kedalion.hardware.ports import PortBindingError


def run(root: Path, ports_path: Path, evidence_dir: Path, run_id: str) -> int:
    identities = load_port_identities(ports_path)
    comports = list(list_ports.comports())
    listing = [
        {
            "device": p.device,
            "vid": p.vid,
            "pid": p.pid,
            "serial": p.serial_number,
            "location": p.location,
        }
        for p in comports
    ]
    try:
        bound, error = bind_ports(identities, comports), None
    except PortBindingError as exc:
        bound, error = {}, str(exc)
    seal_measurement(
        evidence_dir, {"serial_binding.json": {"comports": listing, "bound": bound, "error": error}}
    )
    record, path = record_measurement(
        root,
        evidence_dir,
        criterion="week0-11-serial-binding",
        threshold=float(len(identities)),
        unit="buses",
        label="doc-stated appendix Table 1.27 (each bus resolves to exactly one node)",
        measured_value=float(len(bound)),
        comparator="==",
        run_id=run_id,
    )
    print(error or "\n".join(f"{name} -> {device}" for name, device in bound.items()))
    print(f"{record.outcome} {path.relative_to(root).as_posix()}")
    return 0 if record.outcome == "PASS" else 1
