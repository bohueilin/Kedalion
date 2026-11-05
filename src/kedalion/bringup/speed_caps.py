"""Task 7.50: Table 8a S6 speed caps and the holding-error detector freeze.

Reviewer-kept pilot episodes supply action steps. Task 7.40's held position samples
supply the separate tracking freeze, before normal collection starts.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.freeze import RULES, FreezeRefused, bound_record, freeze
from kedalion.bringup.pilot_freeze import sealed_episodes
from kedalion.bringup.torque_caps import HOLD
from kedalion.evidence.canonical import sha256_hex
from kedalion.gates.episode_qa import load_sidecar
from kedalion.safety.config import load_yaml
from kedalion.safety.limiter import LimitsConfig, is_gripper
from kedalion.safety.units import RawCodec
from kedalion.stats import percentile_nearest_rank

LIMITS = "configs/safety/limits.yaml"
CRITERION = "block1-16-speed-caps"


def motor_keys(limits):
    return {
        f"{arm.removeprefix('follower_')}_{m}"
        for arm, motors in limits.park.rest_pose.items()
        for m in motors
    }


def speed_report(episodes, review, limits, rules):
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
            caps[mode][key] = rules["factor"] * p * ratio
    return {
        "config_version": limits.config_version,
        "ticks": count,
        "kept": [m.episode_index for _, m in kept],
        "p999": p999,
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
    )
    files = {f"{f.name}.{name}": f / name for f in folders for name in ("meta.json", "ticks.jsonl")}
    files |= {"limits.yaml": root / LIMITS, "freeze_rules.yaml": root / RULES}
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
    for current, sealed in ((LIMITS, "limits.yaml"), (RULES, "freeze_rules.yaml")):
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


def freeze_tracking(root, evidence, frozen_by):
    root, evidence = Path(root), Path(evidence)
    record = bound_record(root, HOLD, evidence)
    captures = json.loads((evidence / "hold_load.json").read_bytes())
    limits = LimitsConfig.from_yaml(root / LIMITS)
    if set(captures) != set(limits.park.rest_pose):
        raise FreezeRefused("holding error needs both followers")
    factor = load_yaml(root / RULES)["speed_caps"]["tracking_factor"]
    bounds = {}
    for arm, c in captures.items():
        motors = set(limits.park.rest_pose[arm])
        if (
            set(c["lifted"]) != motors
            or not c["position"]
            or any(set(q) != motors for q in c["position"])
        ):
            raise FreezeRefused("holding error needs position samples for every motor")
        codec = RawCodec.from_lerobot_calibration(c["calibration"])
        goal = codec.decode(c["lifted"])
        observed = [codec.decode(q) for q in c["position"]]
        for motor in motors:
            bounds[f"{arm.removeprefix('follower_')}_{motor}"] = factor * max(
                abs(q[motor] - goal[motor]) for q in observed
            )
    return freeze(
        root,
        LIMITS,
        "config_version",
        {("tracking_error",): bounds},
        {HOLD: record},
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
    args = parser.parse_args(argv)
    try:
        if args.cmd == "measure":
            record, _, report = measure(
                args.root, args.session_dir, args.review, args.evidence_dir, args.run_id
            )
            print(record.outcome, json.dumps(report))
        else:
            fn = freeze_speed if args.cmd == "freeze" else freeze_tracking
            print(json.dumps(fn(args.root, args.evidence_dir, args.frozen_by)))
    except (OSError, ValueError, KeyError) as error:
        print(f"speed_caps: {error}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
