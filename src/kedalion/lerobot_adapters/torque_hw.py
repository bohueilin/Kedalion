"""Block-1 rig captures for the per-mode torque caps (Task 7.40): hold load and gripper tip force.

`uv run python -m kedalion.lerobot_adapters.torque_hw hold-load|tip-force --supervising-human N
 --session-dir S --session-id ID --evidence-dir E --run-id R [--lift-deg D]` from Terminal.app.
Every command first checks the energize preconditions (Week-0 e-stop rows, this session's S2
record, the named supervising human), then opens one follower bus at a time with
feetech_bus.open_feetech_bus (handshake only: no robot.connect(), so lerobot's configure()
writes nothing), switches its torque off, runs a capture of kedalion.bringup.measure, seals the
samples and writes the exit record (kedalion.bringup.torque_caps freezes from it).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from serial.tools import list_ports

from kedalion.bringup.calibration import arm_ids
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.gate import require_energize
from kedalion.bringup.measure import lift_capture, torque_off
from kedalion.bringup.rig import RigConfig, bind_ports, load_port_identities
from kedalion.bringup.torque_caps import HOLD, REGISTERS
from kedalion.lerobot_adapters.feetech_bus import SO101_MOTORS, LeRobotMotorBus, open_feetech_bus
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig
from kedalion.safety.registers import load_write_policy
from kedalion.safety.units import RawCodec

FOLLOWERS = ("follower_left", "follower_right")  # G5 bus names (configs/robots/ports.yaml)
MOTORS = list(SO101_MOTORS)
STANDARD_GRAVITY = 9.80665  # m/s^2, the defined standard gravity (scale grams to newtons)


def follower(root: Path, name: str):
    """(lerobot bus, MotorBus, RawCodec from the committed calibration) of one follower."""
    ids = load_port_identities(root / "configs/robots/ports.yaml")
    port = bind_ports({name: ids[name]}, list_ports.comports())[name]
    rig = RigConfig.from_yaml(root / "configs/robots/rig.yaml", allow_tbd=True)  # no camera
    _, arm_id = arm_ids(rig)[name]
    calibration = json.loads((root / "calibration" / f"{arm_id}.json").read_text(encoding="utf-8"))
    raw = open_feetech_bus(port)
    return raw, LeRobotMotorBus(raw), RawCodec.from_lerobot_calibration(calibration)


def period_s(root: Path) -> float:
    return 1.0 / LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml").loop_hz


def hold_load(args: argparse.Namespace) -> int:
    root = Path(args.root)
    require_energize(
        root, args.supervising_human, session_dir=Path(args.session_dir), session_id=args.session_id
    )
    policy = load_write_policy(root / REGISTERS)
    cap = LimitsConfig.from_yaml(root / "configs/safety/limits.yaml").modes["PARK"].arm
    ticks = round(1.0 / period_s(root))  # one second of samples at the Table 5 loop rate
    captures = {}
    for name in FOLLOWERS:
        input(
            f"{name}: lay the fully extended arm on the padded support (torque off), the heaviest "
            "task object taped in the jaws (S5), nobody inside 0.55 m, then Enter: "
        )
        raw, bus, codec = follower(root, name)
        try:
            torque_off(bus, policy, MOTORS)
            lift = {"shoulder_lift": args.lift_deg}
            captures[name] = lift_capture(
                bus, policy, codec, MOTORS, lift, cap, ticks, period_s(root)
            )
        finally:
            raw.disconnect(disable_torque=False)
    peak = max(
        abs(v) for c in captures.values() for s in c["load"] for m, v in s.items() if m != "gripper"
    )
    evidence = Path(args.evidence_dir)
    seal_measurement(evidence, {"hold_load.json": captures})
    record, path = record_measurement(
        root,
        evidence,
        criterion=HOLD,
        threshold="TBD-measure",
        comparator="record",
        unit="0.1 % duty",
        label="TBD-measure appendix Table 2 addr 48: hold requirement at the worst pose",
        measured_value=float(peak),
        run_id=args.run_id,
        supervising_human=args.supervising_human,
    )
    print(f"{record.outcome} {path.as_posix()} (largest |Present_Load| {peak})")
    return 0
