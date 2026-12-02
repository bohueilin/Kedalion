"""Bring a guarded follower session up (record driver, rollout plugin, commissioning self-tests).

preflight() refuses before any servo is energized: without the Week-0 row-15 records, or with a
TBD-measure value in the follower manifests, in the session registers of the session's mode
and of PARK, or in the class C pinch latch (configs/safety/pinch.yaml). AUTONOMOUS also needs
the measured clamp warning threshold (Table 8c). heartbeat() then starts
McuLink to the e-stop MCU (D-08: one HB per control period while the loop feeds it) and refuses
unless the MCU reports its relay armed, still before any servo is energized. After
robot.connect(), in this order:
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
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from serial.tools import list_ports

from kedalion.bringup.calibration import arm_ids, calibration_snapshot
from kedalion.bringup.checks import serial_timeouts_s
from kedalion.bringup.commissioning import by_register, verify
from kedalion.bringup.pinch import PINCH, PinchConfig, PinchLatch
from kedalion.bringup.rig import RigConfig, bind_ports, load_port_identities
from kedalion.bringup.session_registers import SessionModes, after_connect, change_mode, with_mode
from kedalion.bringup.supervision import (
    Supervisor,
    SupervisorConfig,
    open_session,
    ready_voltage,
)
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.hardware.mcu import ARMED_STATES, McuLink
from kedalion.lerobot_adapters.feetech_bus import (
    SO101_MOTORS,
    LeRobotMotorBus,
    apply_serial_timeout,
)
from kedalion.lerobot_adapters.session_end import cleanup_steps
from kedalion.lerobot_adapters.sidecar_robot import arm_buses
from kedalion.safety.clamp_monitor import ClampMonitor
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig
from kedalion.safety.machine import SupervisorMachine
from kedalion.safety.registers import RegisterManifest, load_write_policy
from kedalion.safety.states import State
from kedalion.safety.stop_actions import TorqueOffRefused, release

FOLLOWERS = {"left": "follower_left", "right": "follower_right"}  # G5 bus names (ports.yaml)
REGISTERS = "configs/safety/registers.yaml"


def follower_buses(robot: Any) -> dict[str, Any]:
    """G5 bus name -> lerobot FeetechMotorsBus of a BiSOFollower."""
    return {FOLLOWERS[side]: bus for side, bus in arm_buses(robot).items()}


def preflight(root: Path, mode: str) -> dict[str, float]:
    """Refusals that need no servo power: the row-15 records and every TBD-measure value of the
    follower manifests and of the session registers of `mode` and of PARK (entered by every
    class-B reaction and by the 60 s HOLD bound, Table 8b), so no session energizes with one."""
    if mode == "AUTONOMOUS":
        limits = LimitsConfig.from_yaml(root / "configs/safety/limits.yaml")
        ClampMonitor(limits.clamp_monitor, limits.loop_hz)  # refuse an unmeasured warning threshold
    limits = LimitsConfig.from_yaml(root / "configs/safety/limits.yaml")
    if mode == "AUTONOMOUS" and limits.tracking_error == "TBD-measure":
        from kedalion.safety.config import NotMeasuredError

        raise NotMeasuredError(
            "tracking_error is TBD-measure; freeze Task 7.40 holding and Task 7.39 pilot errors"
        )
    if mode == "AUTONOMOUS" and limits.measured_caps == "TBD-measure":
        from kedalion.safety.config import NotMeasuredError

        raise NotMeasuredError("measured_caps is TBD-measure; run Task 7.50 first")
    liveness = LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml")
    modes = SessionModes.from_yaml(root / REGISTERS)
    for name in FOLLOWERS.values():
        for needed in dict.fromkeys((mode, "PARK")):
            by_register(with_mode(_manifest(root, name), modes, needed))
    PinchConfig.from_yaml(root / PINCH).measured()  # Table 8b class C latch threshold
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


def registers_match(root: Path, robot: Any, mode: str, report_path: Path | None = None) -> bool:
    """Read-only Table 2 manifest check on every READY entry, including mode and calibration."""
    modes = SessionModes.from_yaml(root / REGISTERS)
    targets = {
        name: with_mode(_manifest(root, name), modes, mode) for name in follower_buses(robot)
    }
    for target in targets.values():
        by_register(target)  # refuse unmeasured values before any bus access
    report = {}
    for name, bus in follower_buses(robot).items():
        readback, mismatches = verify(LeRobotMotorBus(bus), targets[name])
        report[name] = {"readback": readback, "mismatches": [str(m) for m in mismatches]}
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_bytes(canonical_json_bytes({"mode": mode, "buses": report}) + b"\n")
    return bool(report) and all(not row["mismatches"] for row in report.values())


def mode_writer(root: Path, robot: Any) -> Callable[[str], None]:
    """GuardedRobot on_mode: change_mode on each follower bus, refused on any mismatch."""
    modes = SessionModes.from_yaml(root / REGISTERS)

    def write(mode: str) -> None:
        for name, bus in follower_buses(robot).items():
            mismatches = change_mode(LeRobotMotorBus(bus), modes, mode, list(SO101_MOTORS))
            if mismatches:
                raise RuntimeError(f"{name} {mode} session registers: {mismatches}")

    return write


def releaser(robot: Any) -> Callable[[State], None]:
    """Release both followers and confirm every named Torque_Enable register reads zero."""

    def release_all(state: State) -> None:
        buses = {name: LeRobotMotorBus(bus) for name, bus in follower_buses(robot).items()}
        if set(buses) != set(FOLLOWERS.values()):
            raise RuntimeError("torque release unconfirmed: both follower buses are required")
        motors = list(SO101_MOTORS)
        expected = dict.fromkeys(motors, 0)
        failures = []
        # Sync writes have no per-motor acknowledgement. Disable both arms before reading either.
        for name, bus in buses.items():
            try:
                release(bus, motors, state)
            except TorqueOffRefused:
                raise
            except Exception as error:  # noqa: BLE001 (still attempt the other bus)
                failures.append(f"{name} write: {type(error).__name__}: {error}")
        for name, bus in buses.items():
            try:
                observed = bus.sync_read("Torque_Enable", motors)
            except Exception as error:  # noqa: BLE001 (retain both bus outcomes)
                failures.append(f"{name} read: {type(error).__name__}: {error}")
            else:
                if observed != expected:
                    failures.append(
                        f"{name} expected six zero Torque_Enable registers, got {observed}"
                    )
        if failures:
            raise RuntimeError("torque release unconfirmed: " + ", ".join(failures))

    return release_all


def calibration_matches(root: Path) -> bool:
    """READY guard calibration_hash_matches: lerobot's files equal the frozen hashes (S12)."""
    from lerobot.utils.constants import HF_LEROBOT_CALIBRATION  # utils/constants.py:76-77

    rig = RigConfig.from_yaml(root / "configs/robots/rig.yaml")
    frozen = json.loads((root / "calibration" / "manifest.json").read_bytes())
    return calibration_snapshot(Path(HF_LEROBOT_CALIBRATION), rig) == frozen


def ready_guards(
    telemetry: Mapping[str, Any], cfg: SupervisorConfig, calibration_ok: bool
) -> dict[str, bool]:
    """G5's READY guards; reaching this point means the refusals before connect passed."""
    return {
        "registers_match_manifest": True,  # restore_registers raised otherwise
        "supply_voltage_in_band": ready_voltage(telemetry, cfg),
        "ports_bound": True,  # bind_ports raised otherwise
        "calibration_hash_matches": calibration_ok,
        "estop_test_passed": True,  # require_energize(session) raised otherwise
        "supervising_human_named": True,  # require_energize raised otherwise
    }


def heartbeat(root: Path) -> McuLink:
    """D-08 host heartbeat to the e-stop MCU: one HB per control period (Table 5 loop rate) while
    the loop feeds it; it stops once the loop has not fed it for the Table 8b HOLD bound.

    Requires an armed status reply and a current closed contact with an armed relay. The host never
    sends ARM: after an e-stop press, a timeout, a clean close (HB,STOP) or an MCU reset the
    operator runs `python -m kedalion.hardware.mcu arm`, then presses the ARM button."""
    ids = load_port_identities(root / "configs/robots/ports.yaml", section="monitor")
    port = bind_ports(ids, list_ports.comports())["estop_mcu"]
    loop_hz = LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml").loop_hz
    hold_s = LimitsConfig.from_yaml(root / "configs/safety/limits.yaml").hold.max_s
    link = McuLink(port, 1.0 / loop_hz, stale_s=hold_s)
    try:
        reply = link.request("?", hold_s)  # answered in ms; the HOLD bound caps the wait
        if reply is None or reply[0] not in ARMED_STATES or not link.contact_closed_and_armed:
            raise RuntimeError(
                f"e-stop MCU startup unconfirmed (status reply {reply}); "
                "check the contact and relay"
            )
    except BaseException as error:
        with cleanup_steps(error) as attempt, attempt():
            link.close()
        raise
    return link


def start_supervisor(
    root: Path,
    log_path: Path,
    start: State,
    guards: Mapping[str, bool],
    cfg: SupervisorConfig | None = None,
) -> Supervisor:
    """G5's machine from IDLE through ARM and the start events; GuardFailed refuses."""
    cfg = cfg or SupervisorConfig.from_yaml(root / "configs/safety/supervisor.yaml")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    machine = SupervisorMachine(log_path=log_path)
    open_session(machine, start, guards)
    limits = LimitsConfig.from_yaml(root / "configs/safety/limits.yaml")
    liveness = LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml")
    pinch = PinchLatch(PinchConfig.from_yaml(root / PINCH))  # Table 8b class C, S10
    return Supervisor(machine, cfg, limits, liveness, pinch=pinch)
