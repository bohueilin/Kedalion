"""Block-1 rig captures for the per-mode torque caps (Task 7.40): hold load and gripper tip force.

`uv run python -m kedalion.lerobot_adapters.torque_hw hold-load|tip-force --supervising-human N
 --session-dir S --session-id ID --evidence-dir E --run-id R [--lift-deg D]` from Terminal.app.
Every command first checks the energize preconditions (Week-0 e-stop rows, this session's S2
record, the named supervising human), then opens one follower bus at a time with
feetech_bus.open_feetech_bus (handshake only: no robot.connect(), so lerobot's configure()
writes nothing), switches its torque off, runs a capture of kedalion.bringup.measure, seals the
samples and writes the exit record (kedalion.bringup.torque_caps freezes from it).
D-08 as in the drivers (beating): before the first bus opens, guarded_session.heartbeat()
refuses unless the e-stop MCU reports the relay ARMED or RUNNING and starts the beat; every
capture period feeds it (measure.fed), every operator prompt (torque off) runs inside its pause,
and the exit sends HB,STOP, which opens the relay (`mcu arm` and the ARM button before the next
command). A host that dies or hangs mid-capture stops the beat, and the relay drops the arm.
"""

from __future__ import annotations

import argparse
import contextlib
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from serial.tools import list_ports

from kedalion.bringup.calibration import arm_ids
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.factory_registers import capture_eeprom_diff
from kedalion.bringup.freeze import RULES
from kedalion.bringup.gate import require_energize
from kedalion.bringup.measure import closing_sign, fed, grip_capture, lift_capture, torque_off
from kedalion.bringup.rig import RigConfig, bind_ports, load_port_identities
from kedalion.bringup.torque_caps import FORCE, HOLD, REGISTERS, gripper_cap
from kedalion.lerobot_adapters.feetech_bus import SO101_MOTORS, LeRobotMotorBus, open_feetech_bus
from kedalion.lerobot_adapters.guarded_session import heartbeat
from kedalion.safety.config import load_yaml
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig
from kedalion.safety.registers import RegisterManifest, load_write_policy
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


@contextlib.contextmanager
def beating(root: Path) -> Iterator[Any]:
    """The D-08 heartbeat of one capture command (module docstring); HB,STOP on the way out."""
    link = heartbeat(root)  # refuses an unarmed relay; the beat starts before any torque
    try:
        yield link
    finally:
        link.close()


def ask(link: Any, prompt: str) -> str:
    """An operator prompt (torque off): a deliberate wait, so the beat continues (D-08)."""
    with link.paused():
        return input(prompt)


def hold_load(args: argparse.Namespace) -> int:
    root = Path(args.root)
    require_energize(
        root,
        args.supervising_human,
        session_dir=Path(args.session_dir),
        session_id=args.session_id,
        tier="block1",
    )
    policy = load_write_policy(root / REGISTERS)
    from kedalion.sim.commissioning import build_commissioning_limiter

    limits = LimitsConfig.from_yaml(root / "configs/safety/limits.yaml")
    clamps = {name: build_commissioning_limiter(root, name) for name in FOLLOWERS}
    ticks = round(1.0 / period_s(root))  # one second of samples at the Table 5 loop rate
    captures, factory = {}, {}
    with beating(root) as link:
        for name in FOLLOWERS:
            ask(
                link,
                f"{name}: lay the fully extended arm on the padded support (torque off), the "
                "heaviest task object taped in the jaws (S5), nobody inside 0.55 m, then Enter: ",
            )
            raw, bus, codec = follower(root, name)
            try:
                factory[name] = capture_eeprom_diff(bus, root / REGISTERS, name)
                torque_off(bus, policy, MOTORS)
                lift = {"shoulder_lift": args.lift_deg}
                captures[name] = lift_capture(
                    bus,
                    policy,
                    codec,
                    MOTORS,
                    lift,
                    limits.caps_for_mode("PARK", MOTORS, name),
                    ticks,
                    period_s(root),
                    sleep=fed(link.feed),
                    clamp=clamps[name],
                )
            finally:
                raw.disconnect(disable_torque=False)
    peak = max(
        abs(v) for c in captures.values() for s in c["load"] for m, v in s.items() if m != "gripper"
    )
    evidence = Path(args.evidence_dir)
    seal_measurement(evidence, {"hold_load.json": captures, "factory_registers.json": factory})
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


def payload_gate(args: argparse.Namespace) -> int:
    """Owner-authorized pre-EEM Table 10b capture; no EEPROM commissioning."""
    from kedalion.bringup.eem import payload_report
    from kedalion.sim.commissioning import build_commissioning_limiter

    root = Path(args.root)
    require_energize(
        root,
        args.supervising_human,
        session_dir=Path(args.session_dir),
        session_id=args.session_id,
        tier="acceptance",
    )
    rules = load_yaml(root / RULES)["eem"]
    policy = load_write_policy(root / REGISTERS)
    limits = LimitsConfig.from_yaml(root / "configs/safety/limits.yaml")
    manifest = RegisterManifest.from_yaml(root / REGISTERS, "follower")
    ceilings = {m: int(v["Max_Torque_Limit"]) for m, v in manifest.expected.items()}
    clamps = {name: build_commissioning_limiter(root, name) for name in FOLLOWERS}
    hz = LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml").loop_hz
    captures, factory = {}, {}
    with beating(root) as link:
        for name in FOLLOWERS:
            ask(
                link,
                f"{name}: torque off; support the calibrated pose below horizontal. The "
                "measured lift must leave the complete EEM payload at unsupported horizontal "
                "extension. Verify the 12 V C018 unit and S5 mass; "
                "hands out of the 0.55 m zone. Enter: ",
            )
            raw, bus, codec = follower(root, name)
            try:
                factory[name] = capture_eeprom_diff(bus, root / REGISTERS, name)
                torque_off(bus, policy, MOTORS)
                maximum = bus.sync_read("Max_Torque_Limit", MOTORS)
                if any(maximum[m] < ceilings[m] for m in MOTORS):
                    raise ValueError("EEPROM ceiling is below the configured payload limit")
                bus.sync_write("Torque_Limit", ceilings)  # RAM only; configured Table 2 ceiling
                if bus.sync_read("Torque_Limit", MOTORS) != ceilings:
                    raise ValueError("payload Torque_Limit read-back differs")
                captures[name] = lift_capture(
                    bus,
                    policy,
                    codec,
                    MOTORS,
                    {"shoulder_lift": args.lift_deg},
                    limits.caps_for_mode("PARK", MOTORS, name),
                    round(rules["payload_hold_s"] * hz),
                    1.0 / hz,
                    sleep=fed(link.feed),
                    clamp=clamps[name],
                )
                captures[name] |= {"torque_limit": ceilings, "max_torque_readback": maximum}
            finally:
                raw.disconnect(disable_torque=False)
    report = payload_report(captures, rules, hz)
    evidence = Path(args.evidence_dir)
    seal_measurement(
        evidence,
        {"payload.json": report, "hold_load.json": captures, "factory_registers.json": factory},
        {"registers.yaml": root / REGISTERS, "freeze_rules.yaml": root / RULES},
    )
    record, path = record_measurement(
        root,
        evidence,
        criterion="block1-00b-payload-gate",
        threshold=0.0,
        comparator="==",
        unit="failed checks",
        label="doc-stated Table 10b payload gate",
        measured_value=float(report["failed_checks"]),
        run_id=args.run_id,
        supervising_human=args.supervising_human,
    )
    print(f"{record.outcome} {path.as_posix()} {report}")
    return 0 if record.outcome == "PASS" else 1


def jaw_sign(bus, link) -> int:
    ask(link, "Torque is off. Open the jaws fully by hand, take the hand out, then Enter: ")
    open_raw = bus.sync_read("Present_Position", ["gripper"])["gripper"]
    ask(link, "Close the jaws by hand, take the hand out, then Enter: ")
    return closing_sign(open_raw, bus.sync_read("Present_Position", ["gripper"])["gripper"])


def tip_force(args: argparse.Namespace) -> int:
    from kedalion.sim.commissioning import build_commissioning_limiter

    root = Path(args.root)
    require_energize(
        root,
        args.supervising_human,
        session_dir=Path(args.session_dir),
        session_id=args.session_id,
        tier="block1",
    )
    rules = load_yaml(root / RULES)["torque_limit"]
    limits = LimitsConfig.from_yaml(root / "configs/safety/limits.yaml")
    clamps = {name: build_commissioning_limiter(root, name) for name in FOLLOWERS}
    policy = load_write_policy(root / REGISTERS)
    ticks = round(rules["stream_s"] / period_s(root))
    readings, samples, signs, factory = [], {}, {}, {}
    with beating(root) as link:
        for name in FOLLOWERS:
            raw, bus, codec = follower(root, name)
            try:
                factory[name] = capture_eeprom_diff(bus, root / REGISTERS, name)
                torque_off(bus, policy, MOTORS)
                signs[name] = jaw_sign(bus, link)
                closed = codec.encode({"gripper": 100.0 if signs[name] > 0 else 0.0})["gripper"]
                for setting in rules["gripper_settings"]:
                    worst = 0.0
                    for mm in rules["scale_distances_mm"]:
                        ask(
                            link,
                            f"{name} at {setting}: torque off; dowel on the scale {mm} mm from the "
                            "horn axis between the open jaws, hand out, nobody inside 0.55 m, "
                            "Enter: ",
                        )
                        samples[f"{name}/{setting}/{mm}"] = grip_capture(
                            bus,
                            policy,
                            closed,
                            setting,
                            ticks,
                            period_s(root),
                            sleep=fed(link.feed),
                            codec=codec,
                            cap=limits.caps_for_mode("PARK", ["gripper"], name)["gripper"],
                            clamp=clamps[name],
                        )
                        grams = float(ask(link, "Peak scale reading in grams: "))
                        force = grams / 1000.0 * STANDARD_GRAVITY
                        worst = max(worst, force)
                        readings.append(
                            {"arm": name, "setting": setting, "distance_mm": mm, "force_n": force}
                        )
                    if worst > rules["tip_force_max_n"]:
                        break  # Table 8a S7: no higher setting on this gripper
            finally:
                raw.disconnect(disable_torque=False)
    cap, force = gripper_cap(readings, rules)
    evidence = Path(args.evidence_dir)
    payload = {"readings": readings, "samples": samples, "closing_sign": signs, "cap": cap}
    seal_measurement(evidence, {"tip_force.json": payload, "factory_registers.json": factory})
    record, path = record_measurement(
        root,
        evidence,
        criterion=FORCE,
        threshold=float(rules["tip_force_max_n"]),
        comparator="<=",
        unit="N",
        label="doc-stated appendix Table 8e row 10 and Table 8a S7 (tip force on a scale)",
        measured_value=force,
        run_id=args.run_id,
        supervising_human=args.supervising_human,
    )
    print(f"{record.outcome} {path.as_posix()} (gripper Torque_Limit {cap})")
    return 0 if record.outcome == "PASS" else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="torque_hw")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name, fn in (
        ("hold-load", hold_load),
        ("tip-force", tip_force),
        ("payload-gate", payload_gate),
    ):
        p = sub.add_parser(name)
        p.set_defaults(func=fn)
        p.add_argument("--root", default=".")
        for flag in ("--supervising-human", "--session-dir", "--session-id"):
            p.add_argument(flag, required=True)
        p.add_argument("--evidence-dir", required=True)
        p.add_argument("--run-id", required=True)
    for name in ("hold-load", "payload-gate"):
        sub.choices[name].add_argument("--lift-deg", type=float, required=True)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
