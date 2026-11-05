"""Block-1 hardware steps: calibration SOP wrapper and register commissioning.

`uv run python -m kedalion.lerobot_adapters.block1_hw calibrate|snapshot|commission-write|
 readback ...` from Terminal.app. Every command first checks the energize preconditions.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from serial.tools import list_ports

from kedalion.bringup.calibration import (
    arm_ids,
    calibrate_command,
    calibration_file,
    calibration_snapshot,
)
from kedalion.bringup.commands import offline_env
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.gate import require_energize
from kedalion.bringup.rig import RigConfig, bind_ports, load_port_identities
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.safety.registers import RegisterManifest


def _port(root: Path, bus: str) -> str:
    ids = load_port_identities(root / "configs/robots/ports.yaml")
    return bind_ports({bus: ids[bus]}, list_ports.comports())[bus]


def _manifest(root: Path, bus: str, manifest_path: str) -> RegisterManifest:
    """G5's manifest for one bus: its role (follower or leader) from the G5 bus name."""
    role = "follower" if bus.startswith("follower") else "leader"
    return RegisterManifest.from_yaml(root / manifest_path, role)


def _with_calibration(root: Path, bus: str, manifest: RegisterManifest) -> RegisterManifest:
    """Add the calibration-derived limits (Table 2 addr 9/11/31) from the snapshot mirror."""
    _, arm_id = arm_ids(RigConfig.from_yaml(root / "configs/robots/rig.yaml"))[bus]
    calibration = json.loads((root / "calibration" / f"{arm_id}.json").read_text(encoding="utf-8"))
    return manifest.with_calibration(calibration)


def calibrate(args) -> int:
    root = Path(args.root)
    require_energize(
        root, args.supervising_human, session_dir=Path(args.session_dir), session_id=args.session_id
    )
    kind, arm_id = arm_ids(RigConfig.from_yaml(root / "configs/robots/rig.yaml"))[args.bus]
    command = calibrate_command(kind, _port(root, args.bus), arm_id)
    print(" ".join(command))
    return subprocess.run(command, env=offline_env(os.environ), check=False).returncode


def snapshot(args) -> int:
    root = Path(args.root)
    rig = RigConfig.from_yaml(root / "configs/robots/rig.yaml")
    from lerobot.utils.constants import HF_LEROBOT_CALIBRATION  # utils/constants.py:76-77

    cal_root = Path(HF_LEROBOT_CALIBRATION)  # lerobot's resolved path; the variable may be unset
    snap = calibration_snapshot(cal_root, rig)
    mirror = root / "calibration"
    mirror.mkdir(exist_ok=True)
    for kind, arm_id in arm_ids(rig).values():
        source = calibration_file(cal_root, kind, arm_id)
        if source.is_file():
            shutil.copy(source, mirror / f"{arm_id}.json")
    (mirror / "manifest.json").write_bytes(canonical_json_bytes(snap) + b"\n")
    evidence = Path(args.evidence_dir)
    seal_measurement(evidence, {"calibration.json": snap})
    present = sum(digest is not None for digest in snap.values())
    record, path = record_measurement(
        root,
        evidence,
        criterion="block1-01-calibration",
        threshold=float(len(snap)),
        unit="arms",
        comparator="==",
        run_id=args.run_id,
        measured_value=float(present),
        label="doc-stated appendix Table 1.25 (calibration JSON per arm, hash frozen)",
    )
    print(json.dumps(snap, indent=1))
    print(f"{record.outcome} {path.relative_to(root).as_posix()}")
    return 0 if record.outcome == "PASS" else 1
