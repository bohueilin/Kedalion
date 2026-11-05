"""The owner's choice of the follower-manifest values that appendix Table 2 gives as ranges.

Table 2 names a range, not a measurement, for four follower EEPROM values: the arm joints'
Protection_Current (addr 28, 300-350), Protective_Torque (addr 34, 20-35) and Overload_Torque
(addr 36, 60-70), and the gripper's Protection_Time (addr 35, 30-100 per D-07, whose approved
pinch-release default asks for a short time). The ranges are the owner_ranges section of
configs/bringup/freeze_rules.yaml. choose() refuses a missing value and a value outside its
range; record_choice() seals the choice and writes the RECORDED decision record
block1-13-owner-ranges (nothing is measured: the record holds the number of values outside
their range, 0); freeze_choice() binds that record (Task 7.38's bound_record) and writes one
value per register into roles.follower.per_motor of configs/safety/registers.yaml, the arm
values on every motor but the gripper, through Task 7.38's freeze (config_version bump,
frozen_by = the owner named in the sealed choice).

`uv run python -m kedalion.bringup.owner_ranges record --protection-current N
 --protective-torque N --overload-torque N --gripper-protection-time N --owner NAME
 --evidence-dir E --run-id R`, then `... owner_ranges freeze --evidence-dir E`
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.freeze import RULES, FreezeRefused, bound_record, freeze
from kedalion.exit_criteria import ExitRecord
from kedalion.safety.config import load_yaml
from kedalion.safety.registers import RegisterManifest

REGISTERS = "configs/safety/registers.yaml"
CRITERION = "block1-13-owner-ranges"
CHOICE = "choice.json"
GRIPPER = "gripper"


def choose(values: Mapping[str, Mapping[str, int]], rules: Mapping[str, Any]) -> dict:
    """{group: {register: value}} for the groups arm_joints and gripper, refused unless every
    register of the rules has an integer inside its Table 2 range."""
    chosen: dict[str, dict[str, int]] = {}
    for group, ranges in rules.items():
        chosen[group] = {}
        for register, (low, high) in ranges.items():
            value = values.get(group, {}).get(register)
            if value is None:
                raise ValueError(f"{group} {register}: missing owner choice")
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                raise ValueError(f"{group} {register} {value} outside Table 2 range {low}-{high}")
            chosen[group][register] = value
    return chosen


def manifest_edits(root: Path, chosen: Mapping[str, Mapping[str, int]]) -> dict:
    """Key paths of configs/safety/registers.yaml -> value: each arm_joints value on every
    follower motor but the gripper, each gripper value on the gripper."""
    motors = load_yaml(Path(root) / REGISTERS)["motors"]
    groups = {"arm_joints": [m for m in motors if m != GRIPPER], GRIPPER: [GRIPPER]}
    return {
        ("roles", "follower", "per_motor", motor, register): value
        for group, registers in chosen.items()
        for motor in groups[group]
        for register, value in registers.items()
    }


def record_choice(
    root: Path,
    values: Mapping[str, Mapping[str, int]],
    *,
    owner: str,
    evidence_dir: Path,
    run_id: str,
) -> tuple[ExitRecord, Path]:
    """Seal the range-checked choice and write the RECORDED decision record."""
    if not owner.strip():
        raise ValueError("the choice names the owner who made it")
    rules = load_yaml(Path(root) / RULES)["owner_ranges"]
    chosen = choose(values, rules)
    seal_measurement(
        Path(evidence_dir), {CHOICE: {"owner": owner, "values": chosen, "ranges": rules}}
    )
    return record_measurement(
        Path(root),
        Path(evidence_dir),
        criterion=CRITERION,
        threshold=0.0,
        comparator="record",
        unit="values outside range",
        label="doc-stated appendix Table 2 addr 28, 34, 35, 36 ranges; owner choice, D-07",
        measured_value=0.0,
        run_id=run_id,
    )


def freeze_choice(root: Path, evidence_dir: Path) -> dict[str, Any]:
    """Freeze the sealed choice into the follower manifest; refused on missing or changed
    evidence, or on a sealed value outside today's ranges."""
    record = bound_record(Path(root), CRITERION, Path(evidence_dir))
    sealed = json.loads((Path(evidence_dir) / CHOICE).read_bytes())
    try:
        chosen = choose(sealed["values"], load_yaml(Path(root) / RULES)["owner_ranges"])
    except ValueError as error:
        raise FreezeRefused(str(error)) from error
    return freeze(
        Path(root),
        REGISTERS,
        "config_version",
        manifest_edits(Path(root), chosen),
        {CRITERION: record},
        check=lambda p: RegisterManifest.from_yaml(p, "follower"),
        frozen_by=sealed["owner"],
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="owner_ranges")
    sub = parser.add_subparsers(dest="cmd", required=True)
    rec = sub.add_parser("record", help="range-check, seal and record the owner's choice")
    for flag in (
        "--protection-current",
        "--protective-torque",
        "--overload-torque",
        "--gripper-protection-time",
    ):
        rec.add_argument(flag, type=int, required=True)
    for flag in ("--owner", "--run-id"):
        rec.add_argument(flag, required=True)
    frz = sub.add_parser("freeze", help="freeze the recorded choice into the follower manifest")
    for command in (rec, frz):
        command.add_argument("--evidence-dir", required=True, type=Path)
        command.add_argument("--root", default=".", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "freeze":
            entry = freeze_choice(args.root, args.evidence_dir)
            print(f"froze {entry['config']} {entry['version'][0]} -> {entry['version'][1]}")
            return 0
        values = {
            "arm_joints": {
                "Protection_Current": args.protection_current,
                "Protective_Torque": args.protective_torque,
                "Overload_Torque": args.overload_torque,
            },
            GRIPPER: {"Protection_Time": args.gripper_protection_time},
        }
        record, path = record_choice(
            args.root, values, owner=args.owner, evidence_dir=args.evidence_dir, run_id=args.run_id
        )
    except (OSError, ValueError, KeyError, FreezeRefused) as error:
        print(f"owner_ranges: {error}")
        return 2
    print(f"{record.outcome} {path.as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
