"""Block-1 rig capture of the gripper grasp current and duty (Task 7.42; Table 2 addr 28/36, S10).

`uv run python -m kedalion.lerobot_adapters.grasp_hw --supervising-human N --session-dir S
 --session-id ID --evidence-dir E --run-id R --object NAME [--object NAME ...] --trials K` from
Terminal.app. It checks the energize preconditions and refuses while the frozen TELEOP gripper
Torque_Limit (Task 7.40) is TBD-measure; then, for each follower opened without robot.connect(),
it reads the closing direction (jaws opened and closed by hand, torque off) and closes the
gripper alone K times on every named task object at that Torque_Limit, streaming the closed goal
for Table 8e row 10's 5 s and sampling Present_Current, Present_Load and Status
(kedalion.bringup.measure.grip_capture). The samples are sealed and S10-01-grasp-current is
written (RECORDED; kedalion.bringup.pinch freezes from it). The D-08 heartbeat runs as in
torque_hw (beating: refused unless the relay is armed, fed by every capture period, prompts
inside its pause, HB,STOP on exit).
"""

from __future__ import annotations

import argparse
from pathlib import Path

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.factory_registers import capture_eeprom_diff
from kedalion.bringup.freeze import RULES
from kedalion.bringup.gate import require_energize
from kedalion.bringup.measure import fed, grip_capture, torque_off
from kedalion.bringup.pinch import CRITERION, REGISTERS, grasp_values
from kedalion.bringup.session_registers import SessionModes
from kedalion.lerobot_adapters.torque_hw import (
    FOLLOWERS,
    MOTORS,
    ask,
    beating,
    follower,
    jaw_sign,
    period_s,
)
from kedalion.safety.config import load_yaml
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.registers import load_write_policy


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="grasp_hw")
    for flag in ("--supervising-human", "--session-dir", "--session-id", "--evidence-dir"):
        parser.add_argument(flag, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--object", action="append", required=True)
    parser.add_argument("--trials", type=int, required=True)
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    root = Path(args.root)
    require_energize(
        root,
        args.supervising_human,
        session_dir=Path(args.session_dir),
        session_id=args.session_id,
        tier="block1",
    )
    from kedalion.sim.commissioning import build_commissioning_limiter

    limits = LimitsConfig.from_yaml(root / "configs/safety/limits.yaml")
    clamps = {name: build_commissioning_limiter(root, name) for name in FOLLOWERS}
    modes = SessionModes.from_yaml(root / REGISTERS)
    cap = int(modes.values("TELEOP", ["gripper"])["Torque_Limit"]["gripper"])
    rules = load_yaml(root / RULES)
    ticks = round(rules["torque_limit"]["stream_s"] / period_s(root))
    policy = load_write_policy(root / REGISTERS)
    grasps, signs, factory = [], {}, {}
    with beating(root) as link:
        for name in FOLLOWERS:
            raw, bus, codec = follower(root, name)
            try:
                factory[name] = capture_eeprom_diff(bus, root / REGISTERS, name)
                torque_off(bus, policy, MOTORS)
                signs[name] = jaw_sign(bus, link)
                closed = codec.encode({"gripper": 100.0 if signs[name] > 0 else 0.0})["gripper"]
                for obj in args.object:
                    for trial in range(args.trials):
                        ask(
                            link,
                            f"{name}: torque off; {obj} between the open jaws, hands out, Enter: ",
                        )
                        samples = grip_capture(
                            bus,
                            policy,
                            closed,
                            cap,
                            ticks,
                            period_s(root),
                            sleep=fed(link.feed),
                            codec=codec,
                            cap=limits.caps_for_mode("PARK", ["gripper"], name)["gripper"],
                            clamp=clamps[name],
                        )
                        entry = {"arm": name, "object": obj, "trial": trial}
                        grasps.append(entry | {"samples": samples})
            finally:
                raw.disconnect(disable_torque=False)
    grasp = {"closing_sign": signs, "grasps": grasps, "torque_limit": cap}
    evidence = Path(args.evidence_dir)
    try:
        values = grasp_values([s for g in grasps for s in g["samples"]], rules["grasp"])
    except ValueError as error:
        seal_measurement(evidence, {"grasp.json": grasp, "factory_registers.json": factory})
        print(f"grasp_hw: {error}; sealed without an exit record")
        return 1
    seal_measurement(
        evidence, {"grasp.json": grasp, "derived.json": values, "factory_registers.json": factory}
    )
    record, path = record_measurement(
        root,
        evidence,
        criterion=CRITERION,
        threshold="TBD-measure",
        comparator="record",
        unit="6.5 mA steps",
        label="TBD-measure appendix Table 2 addr 28: p95 measured grasp current",
        measured_value=float(values["p95_current_raw"]),
        run_id=args.run_id,
        supervising_human=args.supervising_human,
    )
    print(values)
    print(f"{record.outcome} {path.as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
