"""Bring a guarded follower session up (record driver, rollout plugin, commissioning self-tests).

preflight() refuses before any servo is energized: without the Week-0 row-15 records, or with a
TBD-measure value in the follower manifests or in the session registers of the session's mode
and of PARK. heartbeat() then starts McuLink to the e-stop MCU (D-08: one HB per control period
while the loop feeds it), still before any servo is energized. After robot.connect(), in this
order:
1. apply_timeouts: the appendix Table 5 serial timeout of each follower bus from its Week-0
   row-15 p99.9 record (kedalion.bringup.checks.serial_timeouts_s), set on the bus by
   feetech_bus.apply_serial_timeout.
2. restore_registers: session_registers.after_connect on each follower bus. lerobot's
   configure() overwrote some Table 2 lab values; they are written back, the mode's session
   registers are written (D-09), and every register is read back (Table 8a S7, Table 8d guard 7).
   The read-back goes to the session directory; any mismatch refuses the session before motion.
3. start_supervisor: G5's machine logging to the session directory, ARM with the READY guards
   from ready_guards() (registers, supply voltage from one telemetry reading, calibration hash;
   the ports, the session's e-stop test and the supervising human were refused earlier
   otherwise), the start events, and the Supervisor that GuardedRobot.supervise() attaches
   with mode_writer(), releaser(), the monitoring contact and the link's feed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from kedalion.bringup.calibration import arm_ids
from kedalion.bringup.checks import serial_timeouts_s
from kedalion.bringup.commissioning import by_register
from kedalion.bringup.rig import RigConfig
from kedalion.bringup.session_registers import SessionModes, after_connect, with_mode
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.lerobot_adapters.feetech_bus import LeRobotMotorBus, apply_serial_timeout
from kedalion.lerobot_adapters.sidecar_robot import arm_buses
from kedalion.safety.liveness import LivenessConfig
from kedalion.safety.registers import RegisterManifest, load_write_policy

FOLLOWERS = {"left": "follower_left", "right": "follower_right"}  # G5 bus names (ports.yaml)
REGISTERS = "configs/safety/registers.yaml"


def follower_buses(robot: Any) -> dict[str, Any]:
    """G5 bus name -> lerobot FeetechMotorsBus of a BiSOFollower."""
    return {FOLLOWERS[side]: bus for side, bus in arm_buses(robot).items()}


def preflight(root: Path, mode: str) -> dict[str, float]:
    """Refusals that need no servo power: the row-15 records and every TBD-measure value of the
    follower manifests and of the session registers of `mode` and of PARK (entered by every
    class-B reaction and by the 60 s HOLD bound, Table 8b), so no session energizes with one."""
    liveness = LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml")
    modes = SessionModes.from_yaml(root / REGISTERS)
    for name in FOLLOWERS.values():
        for needed in dict.fromkeys((mode, "PARK")):
            by_register(with_mode(_manifest(root, name), modes, needed))
    return serial_timeouts_s(root, liveness, FOLLOWERS.values())


def apply_timeouts(root: Path, robot: Any) -> dict[str, float]:
    liveness = LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml")
    buses = follower_buses(robot)
    timeouts = serial_timeouts_s(root, liveness, buses)
    for name, bus in buses.items():
        apply_serial_timeout(bus, timeouts[name])
    return timeouts


def _manifest(root: Path, bus_name: str) -> RegisterManifest:
    """G5's follower manifest plus the calibration-derived addr 9/11/31 (snapshot mirror)."""
    _, arm_id = arm_ids(RigConfig.from_yaml(root / "configs/robots/rig.yaml"))[bus_name]
    calibration = json.loads((root / "calibration" / f"{arm_id}.json").read_text(encoding="utf-8"))
    return RegisterManifest.from_yaml(root / REGISTERS, "follower").with_calibration(calibration)


def restore_registers(root: Path, robot: Any, mode: str, report_path: Path) -> dict:
    modes = SessionModes.from_yaml(root / REGISTERS)
    policy = load_write_policy(root / REGISTERS)
    report, mismatches = {}, 0
    for name, bus in follower_buses(robot).items():
        check = after_connect(LeRobotMotorBus(bus), _manifest(root, name), policy, modes, mode)
        report[name] = {
            "rewritten": check.rewritten,
            "readback": check.readback,
            "mismatches": [str(m) for m in check.mismatches],
        }
        mismatches += len(check.mismatches)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_bytes(canonical_json_bytes({"mode": mode, "buses": report}) + b"\n")
    if mismatches:
        raise RuntimeError(f"{mismatches} register mismatch(es) after connect; see {report_path}")
    return report
