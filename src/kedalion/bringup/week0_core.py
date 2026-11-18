"""Week-0 rows that need no hardware library: D-18 storage and the codec freeze.

`uv run python -m kedalion.bringup.week0_core storage|codec --evidence-dir D --run-id R ...`
"""

from __future__ import annotations

import argparse
import os
import re
from pathlib import Path

from kedalion.bringup.config import Week0Config
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.storage import CodecNotFrozen, free_gb, load_recording_config
from kedalion.evidence.canonical import sha256_hex
from kedalion.exit_criteria import RUN_ID_PATTERN, exit_record_path, load_exit_record


def storage(args: argparse.Namespace) -> int:
    root = Path(args.root)
    cfg = Week0Config.from_yaml(root / "configs/bringup/week0.yaml").storage
    dataset = os.environ.get(args.env_var, "")
    if not dataset.strip():  # Path("") would measure the current working directory
        raise SystemExit(f"export {args.env_var} (the dataset volume) before the storage row")
    dataset_dir = Path(dataset)
    if not dataset_dir.is_dir():
        raise SystemExit(f"{args.env_var} must name an existing dataset directory")
    if not args.backup_target.strip():
        raise SystemExit("--backup-target must name the D-18 backup destination")
    if not re.fullmatch(RUN_ID_PATTERN, args.run_id):
        raise SystemExit(f"--run-id must match {RUN_ID_PATTERN}")
    criterion = "week0-02-storage-free-space"
    previous = exit_record_path(root, criterion)
    if previous.exists() and load_exit_record(previous).outcome == "PASS":
        raise FileExistsError(f"{previous.name} already PASS; a passed row is final")
    measured = free_gb(dataset_dir)
    evidence = Path(args.evidence_dir)
    seal_measurement(
        evidence,
        {
            "storage.json": {
                "env_var": args.env_var,
                "free_gb": measured,
                "backup_target": args.backup_target,
            }
        },
    )
    record, path = record_measurement(
        root,
        evidence,
        criterion=criterion,
        threshold=cfg.min_free_gb,
        unit="GB",
        comparator=">=",
        label="doc-stated design D-18",
        measured_value=measured,
        run_id=args.run_id,
    )
    print(f"{record.outcome} {path.relative_to(root).as_posix()} free_gb={measured:.1f}")
    return 0 if record.outcome == "PASS" else 1


def codec(args: argparse.Namespace) -> int:
    root = Path(args.root)
    config_path = root / "configs/data/recording.yaml"
    try:
        load_recording_config(config_path)
        frozen, reason = 1.0, None
    except CodecNotFrozen as error:
        frozen, reason = 0.0, str(error)
    evidence = Path(args.evidence_dir)
    seal_measurement(
        evidence,
        {
            "codec.json": {
                "frozen": bool(frozen),
                "reason": reason,
                "recording_yaml_sha256": sha256_hex(config_path.read_bytes()),
            }
        },
    )
    record, path = record_measurement(
        root,
        evidence,
        criterion="week0-03-codec-frozen",
        threshold=1.0,
        unit="frozen",
        comparator="==",
        label="doc-stated design D-18 (codec frozen before episode one)",
        measured_value=frozen,
        run_id=args.run_id,
    )
    print(f"{record.outcome} {path.relative_to(root).as_posix()} {reason or ''}".rstrip())
    return 0 if record.outcome == "PASS" else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="week0_core")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name, fn in (("storage", storage), ("codec", codec)):
        p = sub.add_parser(name)
        p.add_argument("--evidence-dir", required=True)
        p.add_argument("--run-id", required=True)
        p.add_argument("--root", default=".")
        p.set_defaults(func=fn)
        if name == "storage":
            p.add_argument("--env-var", default="HF_LEROBOT_HOME")
            p.add_argument("--backup-target", required=True, help="name of the D-18 backup target")
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
