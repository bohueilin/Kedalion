"""Task 7.50: Table 8a S6 speed caps and the holding-error detector freeze.

Reviewer-kept pilot episodes supply action steps. Task 7.40's held position samples
supply the separate tracking freeze, before normal collection starts.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.freeze import RULES, FreezeRefused, bound_record, freeze
from kedalion.bringup.pilot_freeze import CRITERION as PILOT
from kedalion.bringup.pilot_freeze import sealed_episodes
from kedalion.bringup.torque_caps import HOLD
from kedalion.evidence.canonical import sha256_hex
from kedalion.gates.episode_qa import load_sidecar
from kedalion.safety.config import NotMeasuredError, load_yaml, measured
from kedalion.safety.limiter import LimitsConfig, is_gripper
from kedalion.safety.units import RESOLUTION, RawCodec
from kedalion.stats import percentile_nearest_rank

LIMITS = "configs/safety/limits.yaml"
CRITERION = "block1-16-speed-caps"
REGISTERS = "configs/safety/registers.yaml"


def motor_keys(limits):
    return {
        f"{arm.removeprefix('follower_')}_{m}"
        for arm, motors in limits.park.rest_pose.items()
        for m in motors
    }


def speed_report(episodes, review, limits, rules, velocity):
    if any(review.get(str(meta.episode_index)) not in ("keep", "reject") for _, meta in episodes):
        raise ValueError("review needs keep or reject for every pilot episode")
    kept = [(ticks, meta) for ticks, meta in episodes if review[str(meta.episode_index)] == "keep"]
    if len(kept) < rules["min_episodes"]:
        raise ValueError(f"need {rules['min_episodes']} kept pilot episodes")
    count = sum(len(ticks) for ticks, _ in kept)
    if count < rules["min_ticks"]:
        raise ValueError(f"need {rules['min_ticks']} kept pilot ticks")
    steps = {k: [] for k in motor_keys(limits)}
    for ticks, _ in kept:
        if not ticks or any(set(t.a_raw) != set(steps) for t in ticks):
            raise ValueError("pilot must contain every motor of both followers")
        for previous, tick in zip(ticks, ticks[1:], strict=False):
            for key in steps:
                steps[key].append(abs(tick.a_raw[key] - previous.a_raw[key]))
    p999 = {k: percentile_nearest_rank(v, rules["percentile"]) for k, v in steps.items()}
    if any(v <= 0 for v in p999.values()):
        raise ValueError(
            "pilot has no positive p99.9 step for a motor; collect motion, no invented floor"
        )
    caps = {}
    for mode, cfg in limits.modes.items():
        caps[mode] = {}
        for key, p in p999.items():
            field = "gripper" if is_gripper(key) else "arm"
            ratio = getattr(cfg, field) / getattr(limits.modes["TELEOP"], field)
            caps[mode][key] = (
                getattr(cfg, field) if mode in ("PARK", "RECOVERY") else rules["factor"] * p * ratio
            )
            if mode in ("TELEOP", "AUTONOMOUS") and not is_gripper(key):
                spec = velocity[mode]
                raw = spec[key.split("_", 1)[1]] if isinstance(spec, dict) else spec
                ceiling = measured(raw, f"{mode}.Goal_Velocity") * 360 / RESOLUTION / limits.loop_hz
                if caps[mode][key] > ceiling:
                    raise ValueError(
                        f"STOP: {mode} {key} cap exceeds Goal_Velocity; owner decision"
                    )
    park_worst = {}
    for arm, motors in limits.park.rest_pose.items():
        rest = limits.park.rest_for(arm, motors)
        for motor, position in rest.items():
            key = f"{arm.removeprefix('follower_')}_{motor}"
            distance = max(
                abs(t.q_follower_deg[key] - position) for ticks, _ in kept for t in ticks
            )
            seconds = math.ceil(distance / caps["PARK"][key]) / limits.loop_hz + limits.park.still_s
            park_worst[key] = seconds
            if seconds > limits.park.timeout_s:
                raise ValueError(f"STOP: {key} worst-case PARK exceeds park.timeout_s")
    return {
        "config_version": limits.config_version,
        "ticks": count,
        "kept": [m.episode_index for _, m in kept],
        "p999": p999,
        "park_worst_s": park_worst,
        "caps": caps,
    }


def measure(root, session, review_path, evidence, run_id):
    root, session, evidence = Path(root), Path(session), Path(evidence)
    folders = sorted((session / "gate1").glob("episode_*"))
    review = json.loads(Path(review_path).read_bytes())
    report = speed_report(
        [load_sidecar(f) for f in folders],
        review,
        LimitsConfig.from_yaml(root / LIMITS),
        load_yaml(root / RULES)["speed_caps"],
        {
            mode: cfg["Goal_Velocity"]
            for mode, cfg in load_yaml(root / REGISTERS)["session_modes"].items()
        },
    )
    files = {f"{f.name}.{name}": f / name for f in folders for name in ("meta.json", "ticks.jsonl")}
    files |= {
        "limits.yaml": root / LIMITS,
        "freeze_rules.yaml": root / RULES,
        "registers.yaml": root / REGISTERS,
    }
    seal_measurement(evidence, {"speed.json": report, "review.json": review}, files)
    record, path = record_measurement(
        root,
        evidence,
        criterion=CRITERION,
        threshold="TBD-measure",
        comparator="record",
        unit="ticks",
        label="TBD-measure Table 8a S6 measured speed caps; Task 7.50",
        measured_value=float(report["ticks"]),
        run_id=run_id,
    )
    return record, path, report


def freeze_speed(root, evidence, frozen_by):
    root, evidence = Path(root), Path(evidence)
    record = bound_record(root, CRITERION, evidence)
    for current, sealed in (
        (LIMITS, "limits.yaml"),
        (RULES, "freeze_rules.yaml"),
        (REGISTERS, "registers.yaml"),
    ):
        if sha256_hex((root / current).read_bytes()) != sha256_hex(
            (evidence / sealed).read_bytes()
        ):
            raise FreezeRefused("speed capture config changed; measure again")
    report = json.loads((evidence / "speed.json").read_bytes())
    derived = speed_report(
        sealed_episodes(evidence),
        json.loads((evidence / "review.json").read_bytes()),
        LimitsConfig.from_yaml(root / LIMITS),
        load_yaml(root / RULES)["speed_caps"],
        {
            mode: cfg["Goal_Velocity"]
            for mode, cfg in load_yaml(root / REGISTERS)["session_modes"].items()
        },
    )
    if report != derived:
        raise FreezeRefused("speed.json does not re-derive")
    return freeze(
        root,
        LIMITS,
        "config_version",
        {
            ("measured_caps",): report["caps"],
            ("clamp_monitor", "warning_clamped_ticks_in_window"): "TBD-measure",
        },
        {CRITERION: record},
        check=LimitsConfig.from_yaml,
        frozen_by=frozen_by,
    )


TRACKING = "block1-18-tracking-error"


def tracking_report(captures, episodes, review, limits, rules):
    """D-F: arm-only bound from static and kept in-motion errors, with encoder floor."""
    if set(captures) != set(limits.park.rest_pose):
        raise ValueError("holding error needs both followers")
    static = {}
    for arm, c in captures.items():
        motors = {m for m in limits.park.rest_pose[arm] if not is_gripper(m)}
        if (
            not motors <= set(c["lifted"])
            or not c["position"]
            or any(not motors <= set(q) for q in c["position"])
        ):
            raise ValueError("holding error needs position samples for every arm motor")
        codec = RawCodec.from_lerobot_calibration(c["calibration"])
        goal = codec.decode(c["lifted"])
        observed = [codec.decode(q) for q in c["position"]]
        for motor in motors:
            static[f"{arm.removeprefix('follower_')}_{motor}"] = max(
                abs(q[motor] - goal[motor]) for q in observed
            )
    if any(review.get(str(m.episode_index)) not in ("keep", "reject") for _, m in episodes):
        raise ValueError("review needs keep or reject for every pilot episode")
    kept = [(t, m) for t, m in episodes if review[str(m.episode_index)] == "keep"]
    if len(kept) < rules["min_episodes"] or sum(len(t) for t, _ in kept) < rules["min_ticks"]:
        raise ValueError("tracking error needs the Task 7.39 kept pilot episodes and ticks")
    motion = {k: [] for k in static}
    for ticks, _ in kept:
        for previous, tick in zip(ticks, ticks[1:], strict=False):
            for key in motion:
                motion[key].append(abs(previous.a_clamped[key] - tick.q_follower_deg[key]))
    p999 = {k: percentile_nearest_rank(v, rules["percentile"]) for k, v in motion.items()}
    bounds = {
        k: max(
            rules["tracking_factor"] * static[k],
            rules["tracking_factor"] * p999[k],
            360 / RESOLUTION,
        )
        for k in static
    }
    return {
        "static": static,
        "static_below_step": sorted(k for k, v in static.items() if v < 360 / RESOLUTION),
        "motion_p999": p999,
        "bounds": bounds,
        "kept": [m.episode_index for _, m in kept],
        "ticks": sum(len(t) for t, _ in kept),
        "config_version": limits.config_version,
    }


def pilot_register_profiles(evidence, limits):
    """Actual per-mode read-backs sealed by Task 7.39, not assumed manifest values."""
    profiles = {}
    for path in sorted(Path(evidence).glob("registers.*.json")):
        record = json.loads(path.read_bytes())
        if record.get("mode") not in limits.modes:
            raise ValueError("pilot register record has no recognized mode")
        mode, buses = record["mode"], record.get("buses", {})
        if set(buses) != set(limits.park.rest_pose):
            raise ValueError("pilot register read-back needs both follower buses")
        profile = {}
        for arm, motors in limits.park.rest_pose.items():
            if buses[arm].get("mismatches") != []:
                raise ValueError("pilot register read-back contains mismatches")
            readback = buses[arm].get("readback", {})
            selected = {reg: readback.get(reg, {}) for reg in ("Acceleration", "Goal_Velocity")}
            if any(
                set(values) != set(motors) or any(type(v) is not int for v in values.values())
                for values in selected.values()
            ):
                raise ValueError(
                    "pilot register read-back lacks measured Acceleration/Goal_Velocity"
                )
            profile[arm] = selected
        if mode in profiles and profile != profiles[mode]:
            raise ValueError("pilot register profile changed within a mode; retain separate pilots")
        profiles[mode] = profile
    if "TELEOP" not in profiles:
        raise ValueError("pilot register read-back for TELEOP is missing; recapture pilot evidence")
    return profiles


def freeze_tracking(root, evidence, frozen_by, *, hold_evidence, pilot_evidence, run_id):
    root, evidence = Path(root), Path(evidence)
    hold_evidence, pilot_evidence = Path(hold_evidence), Path(pilot_evidence)
    records = {
        HOLD: bound_record(root, HOLD, hold_evidence),
        PILOT: bound_record(root, PILOT, pilot_evidence),
    }
    limits = LimitsConfig.from_yaml(root / LIMITS)
    profiles = pilot_register_profiles(pilot_evidence, limits)
    report = tracking_report(
        json.loads((hold_evidence / "hold_load.json").read_bytes()),
        sealed_episodes(pilot_evidence),
        json.loads((pilot_evidence / "review.json").read_bytes()),
        LimitsConfig.from_yaml(root / LIMITS),
        load_yaml(root / RULES)["speed_caps"],
    )
    report["pilot_register_profiles"] = profiles
    files = {p.name: p for p in pilot_evidence.glob("episode_*.*")}
    files |= {p.name: p for p in pilot_evidence.glob("registers.*.json")}
    files |= {
        "review.json": pilot_evidence / "review.json",
        "hold_load.json": hold_evidence / "hold_load.json",
        "limits.yaml": root / LIMITS,
        "freeze_rules.yaml": root / RULES,
    }
    seal_measurement(
        evidence,
        {
            "tracking.json": report,
            "sources.json": {k: r.model_dump(mode="json") for k, r in records.items()},
        },
        files,
    )
    record, _ = record_measurement(
        root,
        evidence,
        criterion=TRACKING,
        threshold="TBD-measure",
        comparator="record",
        unit="deg",
        label="TBD-measure Table 8a S6; Run 4 D-F arm tracking",
        measured_value=max(report["bounds"].values()),
        run_id=run_id,
    )
    records[TRACKING] = record
    return freeze(
        root,
        LIMITS,
        "config_version",
        {("tracking_error",): report["bounds"]},
        records,
        check=LimitsConfig.from_yaml,
        frozen_by=frozen_by,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(prog="speed_caps")
    sub = parser.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure")
    m.add_argument("--session-dir", required=True, type=Path)
    m.add_argument("--review", required=True, type=Path)
    m.add_argument("--run-id", required=True)
    for name in ("freeze", "tracking"):
        sub.add_parser(name).add_argument("--frozen-by", required=True)
    for p in sub.choices.values():
        p.add_argument("--root", default=".", type=Path)
        p.add_argument("--evidence-dir", required=True, type=Path)
    sub.choices["tracking"].add_argument("--hold-evidence", required=True, type=Path)
    sub.choices["tracking"].add_argument("--pilot-evidence", required=True, type=Path)
    sub.choices["tracking"].add_argument("--run-id", required=True)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "measure":
            record, _, report = measure(
                args.root, args.session_dir, args.review, args.evidence_dir, args.run_id
            )
            print(record.outcome, json.dumps(report))
        else:
            extra = (
                {}
                if args.cmd == "freeze"
                else {
                    "hold_evidence": args.hold_evidence,
                    "pilot_evidence": args.pilot_evidence,
                    "run_id": args.run_id,
                }
            )
            fn = freeze_speed if args.cmd == "freeze" else freeze_tracking
            print(json.dumps(fn(args.root, args.evidence_dir, args.frozen_by, **extra)))
    except (OSError, ValueError, KeyError, FreezeRefused, NotMeasuredError) as error:
        print(f"speed_caps: {error}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
