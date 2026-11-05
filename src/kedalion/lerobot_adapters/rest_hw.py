"""Block-1 rig capture of the rest pose and the at-rest position noise (Task 7.41).

`uv run python -m kedalion.lerobot_adapters.rest_hw --supervising-human N --session-dir S
 --session-id ID --evidence-dir E --run-id R` from Terminal.app. It checks the energize
preconditions, then for each follower (torque off, placed by hand on its padded rest fixture,
hands out) opens the bus without robot.connect() and runs kedalion.bringup.measure.rest_capture:
positions with torque off over one Table 8b still window, then held where the arm rests, torque
on, for still_min_ticks periods. The samples, each unit's calibration and its SHA-256 are sealed
and block1-11-rest-pose is written (RECORDED; kedalion.bringup.rest_pose freezes from it). The
D-08 heartbeat runs as in torque_hw (beating: refused unless the relay is armed, fed by every
capture period, prompts inside its pause, HB,STOP on exit).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.factory_registers import capture_eeprom_diff
from kedalion.bringup.freeze import RULES
from kedalion.bringup.gate import require_energize
from kedalion.bringup.measure import fed, rest_capture, torque_off
from kedalion.bringup.rest_pose import CRITERION, LIMITS, committed_calibration, rest_values
from kedalion.evidence.canonical import sha256_hex
from kedalion.lerobot_adapters.torque_hw import (
    FOLLOWERS,
    MOTORS,
    ask,
    beating,
    follower,
    period_s,
)
from kedalion.safety.config import load_yaml
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.registers import load_write_policy


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="rest_hw")
    for flag in ("--supervising-human", "--session-dir", "--session-id", "--evidence-dir"):
        parser.add_argument(flag, required=True)
    parser.add_argument("--run-id", required=True)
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
    limits = LimitsConfig.from_yaml(root / LIMITS)
    rules = load_yaml(root / RULES)["rest"]
    policy = load_write_policy(root / "configs/safety/registers.yaml")
    captures, factory = {}, {}
    with beating(root) as link:
        for name in FOLLOWERS:
            ask(
                link,
                f"{name}: torque off; set the arm on its padded rest fixture, hands out, Enter: ",
            )
            raw, bus, _ = follower(root, name)
            try:
                factory[name] = capture_eeprom_diff(
                    bus, root / "configs/safety/registers.yaml", name
                )
                torque_off(bus, policy, MOTORS)
                capture = rest_capture(
                    bus,
                    policy,
                    MOTORS,
                    limits.ticks(limits.park.still_s),
                    int(rules["still_min_ticks"]),
                    period_s(root),
                    sleep=fed(link.feed),
                )
            finally:
                raw.disconnect(disable_torque=False)
            calibration = committed_calibration(root, name)
            captures[name] = capture | {
                "calibration": json.loads(calibration),
                "calibration_sha256": sha256_hex(calibration),
            }
    evidence = Path(args.evidence_dir)
    try:
        values = rest_values(captures, limits.park.rest_tolerance_arm_deg, rules)
    except ValueError as error:
        seal_measurement(evidence, {"rest.json": captures, "factory_registers.json": factory})
        print(f"rest_hw: {error}; sealed without an exit record, measure again")
        return 1
    seal_measurement(
        evidence, {"rest.json": captures, "derived.json": values, "factory_registers.json": factory}
    )
    record, path = record_measurement(
        root,
        evidence,
        criterion=CRITERION,
        threshold="TBD-measure",
        comparator="record",
        unit="deg per period",
        label="TBD-measure appendix Table 8b PARK_THEN_RELEASE rest pose and stillness",
        measured_value=values["still_max_step_arm_deg"],
        run_id=args.run_id,
        supervising_human=args.supervising_human,
    )
    print(json.dumps(values, sort_keys=True))
    print(f"{record.outcome} {path.as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
