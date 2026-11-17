"""Block-1 hardware steps: calibration SOP wrapper and register commissioning.

`uv run python -m kedalion.lerobot_adapters.block1_hw calibrate|snapshot|commission-write|
 readback ...` from Terminal.app. Every command first checks the energize preconditions.
"""

from __future__ import annotations

import argparse
import json
import os
import re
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
from kedalion.bringup.commissioning import verify, write_registers
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.gate import require_energize
from kedalion.bringup.rig import RigConfig, bind_ports, load_port_identities
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.exit_criteria import RUN_ID_PATTERN, exit_record_path, load_exit_record
from kedalion.lerobot_adapters.feetech_bus import LeRobotMotorBus, open_feetech_bus
from kedalion.lerobot_adapters.torque_hw import beating
from kedalion.lerobot_adapters.torque_hw import follower as _joint_map_follower
from kedalion.safety.registers import RegisterManifest, load_write_policy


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
        root,
        args.supervising_human,
        session_dir=Path(args.session_dir),
        session_id=args.session_id,
        tier="acceptance",
    )
    kind, arm_id = arm_ids(RigConfig.from_yaml(root / "configs/robots/rig.yaml"))[args.bus]
    command = calibrate_command(kind, _port(root, args.bus), arm_id)
    print(" ".join(command))
    with beating(root) as link:
        with link.paused():  # interactive calibration is a deliberate wait, with D-08 beating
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


def commission_write(args) -> int:
    root = Path(args.root)
    require_energize(
        root,
        args.supervising_human,
        session_dir=Path(args.session_dir),
        session_id=args.session_id,
        tier="block1",
    )
    manifest = _manifest(root, args.bus, args.manifest)
    policy = load_write_policy(root / args.manifest)
    bus = open_feetech_bus(_port(root, args.bus))
    order = write_registers(LeRobotMotorBus(bus), manifest, policy)
    bus.disconnect(disable_torque=False)
    print("written:", ", ".join(order))
    print("Now power-cycle the 12 V and 5 V supplies (Table 2 rule), then run `readback`.")
    return 0


def readback(args) -> int:
    root, session = Path(args.root), Path(args.session_dir)
    require_energize(
        root, args.supervising_human, session_dir=session, session_id=args.session_id, tier="block1"
    )
    results, total = {}, 0
    for item in args.bus:
        name, manifest_path = item.split("=", 1)
        manifest = _with_calibration(root, name, _manifest(root, name, manifest_path))
        bus = open_feetech_bus(_port(root, name))
        values, mismatches = verify(LeRobotMotorBus(bus), manifest)
        bus.disconnect(disable_torque=False)
        results[name] = {"readback": values, "mismatches": [str(m) for m in mismatches]}
        total += len(mismatches)
    evidence = Path(args.evidence_dir)
    seal_measurement(evidence, {"register_readback.json": results})
    criterion = "S7-01-register-readback" if args.per_session else "block1-02-register-readback"
    record, path = record_measurement(
        root,
        evidence,
        write_to=session if args.per_session else None,
        criterion=criterion,
        threshold=0.0,
        unit="mismatches",
        comparator="==",
        run_id=args.run_id,
        measured_value=float(total),
        supervising_human=args.supervising_human,
        label="doc-stated appendix Table 2 rule and Table 8d guard 7",
    )
    print(f"{record.outcome} {path.as_posix()}")
    return 0 if record.outcome == "PASS" else 1


def joint_map(args) -> int:
    """Read-only, torque-off reference capture before EEM; no register writes or goal sends."""
    from kedalion.bringup.joint_map import (
        CaptureRefusal,
        criterion,
        owner_measurements,
        record_map,
        seal_refusal,
    )
    from kedalion.sim.identification import JointMapUnidentifiable
    from kedalion.sim.model import MOTORS

    root = Path(args.root)
    owner, _ = owner_measurements(root, args.bus, args.measurements)
    # Same prerequisites as pre-EEM acceptance, without permission to enable torque.
    require_energize(
        root,
        args.supervising_human,
        session_dir=Path(args.session_dir),
        session_id=args.session_id,
        tier="acceptance",
    )
    # Refuse before the heartbeat link, the follower or any placement prompt opens.
    evidence = Path(args.evidence_dir)
    exit_path = exit_record_path(root, criterion(args.bus.removeprefix("follower_")))
    if evidence.exists():
        refusal = f"--evidence-dir {evidence.as_posix()} already exists; it must be new"
    elif not re.fullmatch(RUN_ID_PATTERN, args.run_id):
        refusal = f"--run-id {args.run_id!r} does not match {RUN_ID_PATTERN}"
    elif exit_path.is_file() and load_exit_record(exit_path).outcome == "PASS":
        refusal = f"{exit_path.name} already holds a PASS; a passed row is final"
    else:
        refusal = None
    if refusal:
        print(f"REFUSED {refusal}")
        return 2
    positions = []
    with beating(root) as link:
        raw, bus, codec = _joint_map_follower(root, args.bus)
        try:
            for pose in owner["poses"]:
                for phase in ("before placement", "before capture"):
                    torque = bus.sync_read("Torque_Enable", MOTORS)
                    if set(torque) != set(MOTORS) or any(torque.values()):
                        raise ValueError("joint-map requires every motor torque off; no write sent")
                    if phase == "before placement":
                        with link.paused():
                            input(
                                f"{args.bus}: torque is off. Support and place {pose['name']} "
                                "at its measured reference, then remove hands and press Enter: "
                            )
                values = codec.decode(bus.sync_read("Present_Position", MOTORS))
                positions.append({name + ".pos": value for name, value in values.items()})
        finally:
            raw.disconnect(disable_torque=False)
    try:
        record, path, report = record_map(
            root, args.bus, owner, positions, evidence, args.run_id, args.supervising_human
        )
    except (CaptureRefusal, JointMapUnidentifiable) as error:
        seal_refusal(
            root, args.bus, owner, positions, evidence, args.run_id, args.supervising_human, error
        )
        reason = str(error).partition("; second-best candidate=")[0]
        print(
            f"REFUSED {reason}; captures sealed in {evidence.as_posix()}; "
            "no exit record written; rerun with a new --evidence-dir"
        )
        return 2
    for pose, error in zip(owner["poses"], report["residuals_mm"], strict=True):
        print(f"{pose['name']}: FK residual {error:.6f} mm")
    print(f"{record.outcome} {path.as_posix()}")
    return 0 if record.outcome == "PASS" else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="block1_hw")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name, fn in (
        ("calibrate", calibrate),
        ("snapshot", snapshot),
        ("commission-write", commission_write),
        ("readback", readback),
        ("joint-map", joint_map),
    ):
        p = sub.add_parser(name)
        p.add_argument("--root", default=".")
        p.set_defaults(func=fn)
        if name != "snapshot":
            p.add_argument("--supervising-human", required=True)
            p.add_argument("--session-dir", required=True)
            p.add_argument("--session-id", required=True)
        if name in ("snapshot", "readback", "joint-map"):
            p.add_argument("--evidence-dir", required=True)
            p.add_argument("--run-id", required=True)
    sub.choices["joint-map"].add_argument(
        "--bus", choices=("follower_left", "follower_right"), required=True
    )
    sub.choices["joint-map"].add_argument("--measurements", required=True)
    sub.choices["calibrate"].add_argument("--bus", required=True)
    sub.choices["commission-write"].add_argument("--bus", required=True)
    sub.choices["commission-write"].add_argument("--manifest", required=True)
    sub.choices["readback"].add_argument(
        "--bus",
        action="append",
        required=True,
        help="NAME=configs/safety/<manifest>.yaml, repeatable",
    )
    sub.choices["readback"].add_argument(
        "--per-session",
        action="store_true",
        help="write S7-01-register-readback into the session dir",
    )
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
