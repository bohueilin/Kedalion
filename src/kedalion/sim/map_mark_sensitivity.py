"""Pair the D-P map gate under planted D-M wrist-roll and jaw reference errors."""

import argparse
import json
import math
import re
import statistics
import sys
from collections.abc import Mapping
from functools import partial
from pathlib import Path

from kedalion.sim import joint_map_sensitivity as base
from kedalion.sim import map_sensitivity_pairs
from kedalion.sim.map_sensitivity_pairs import POINTS
from kedalion.sim.model import file_sha256

AXES = ("roll_neutral_deg", "roll_positive_90_deg", "jaw_at_0_deg", "jaw_at_100_deg")
GROUPS = {
    "gripperframe": {"gripperframe"},
    "fixed_jaw": {n for n in POINTS if n.startswith("fixed_jaw_")},
    "moving_jaw": {n for n in POINTS if n.startswith("moving_jaw_")},
    "camera_mount": {n for n in POINTS if n.startswith("camera_box")},
}


def mark_readings(truth, values):
    neutral, positive, closed, opened = values
    roll = truth.wrist_roll
    offset = math.degrees(roll.offset_rad)
    return {
        "wrist_roll_marks_deg": {
            "neutral": -offset / roll.scale + neutral,
            "positive_90": (90 - offset) / roll.scale + positive,
        },
        "gripper_endpoints_rad": {
            "model_rad_at_0": truth.gripper.model_rad_at_0 + math.radians(closed),
            "model_rad_at_100": truth.gripper.model_rad_at_100 + math.radians(opened),
        },
    }


def _paired(control, scenario):
    a_model, b_model = control["model"], dict(scenario["model"])
    del b_model["fit_only_owner_reference_inputs"]
    if a_model != b_model or control["seed"] != scenario["seed"]:
        raise ValueError("model, truth, code, error draws or seed differ between scenarios")
    ref = control["reference_mm"]
    common = []
    counts = dict.fromkeys(("both_accepted", "control_only", "candidate_only", "both_refused"), 0)
    for a, b in zip(control["trial_results"], scenario["trial_results"], strict=True):
        if any(
            a[k] != b[k]
            for k in (
                "trial",
                "poses",
                "capture_posture_sha256",
                "audit_posture_sha256",
                "measured_xyz_sha256",
            )
        ):
            raise ValueError("capture, XYZ or independent audit inputs differ within a pair")
        al, bl = a["audit_max_mm"], b["audit_max_mm"]
        if al is not None and bl is not None:
            if set(al) != POINTS or set(bl) != POINTS:
                raise ValueError("paired accepted trial lacks all 23 landmarks")
            common.append((al, bl))
            outcome = "both_accepted"
        elif al is not None:
            outcome = "control_only"
        elif bl is not None:
            outcome = "candidate_only"
        else:
            outcome = "both_refused"
        counts[outcome] += 1

    def summarize(names):
        pairs = [(max(a[n] for n in names), max(b[n] for n in names)) for a, b in common]
        return {
            "n_common": len(pairs),
            "control_max_mm": max((a for a, _ in pairs), default=None),
            "candidate_max_mm": max((b for _, b in pairs), default=None),
            "median_paired_delta_mm": statistics.median(b - a for a, b in pairs) if pairs else None,
            "crossed_above_reference": sum(a <= ref < b for a, b in pairs),
            "crossed_to_or_below_reference": sum(b <= ref < a for a, b in pairs),
        }

    def all_accepted(report):
        accepted = [
            r["audit_max_mm"] for r in report["trial_results"] if r["audit_max_mm"] is not None
        ]
        return {
            "n": len(accepted),
            "landmark_max_mm": {
                name: max((values[name] for values in accepted), default=None)
                for name in sorted(POINTS)
            },
        }

    return {
        "outcomes": counts,
        "all_accepted": {"control": all_accepted(control), "candidate": all_accepted(scenario)},
        "common_landmarks": {n: summarize([n]) for n in sorted(POINTS)},
        "groups": {group: summarize(names) for group, names in GROUPS.items()},
    }


def run(root, scenarios, **options):
    if not isinstance(scenarios, Mapping) or not scenarios:
        raise ValueError("supply at least one named four-axis mark perturbation")
    for name, values in scenarios.items():
        if (
            not isinstance(name, str)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name)
            or name == "control"
        ):
            raise ValueError("scenario names must be distinct identifiers other than control")
        if (
            not isinstance(values, (tuple, list))
            or len(values) != 4
            or not all(type(v) in (int, float) and math.isfinite(v) for v in values)
        ):
            raise ValueError("each scenario needs four finite signed mark errors in degrees")
    control = base.run_study(root, **options)
    results = {}
    for name, values in scenarios.items():
        trial = base._run_study(root, **options, references=partial(mark_readings, values=values))
        results[name] = {
            "planted_errors_deg": dict(zip(AXES, values, strict=True)),
            "owner_inputs": trial["model"]["fit_only_owner_reference_inputs"],
            "study": trial,
            "paired": _paired(control, trial),
        }
    return {
        "schema_id": "kedalion.map-mark-sensitivity.v1",
        "scope": "SIMULATION_ONLY",
        "interpretation": "Planted reference deviations; physical error rates are unknown.",
        "model_settings_sha256": control["model"]["config_sha256"][base.MODEL],
        "producer_sha256": file_sha256(__file__),
        "landmark_definition_sha256": file_sha256(map_sensitivity_pairs.__file__),
        "control": control,
        "scenarios": results,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--trials", required=True, type=int)
    parser.add_argument("--audit-poses", required=True, type=int)
    parser.add_argument(
        "--max-poses", required=True, type=int, help="per-scenario generation budget"
    )
    parser.add_argument("--noise-sd-mm", required=True, type=float)
    parser.add_argument("--bias-mm", required=True, type=float, nargs=3)
    parser.add_argument(
        "--scenario",
        required=True,
        nargs=5,
        action="append",
        metavar=("NAME", "ROLL_NEUTRAL", "ROLL_90", "JAW_CLOSED", "JAW_OPEN"),
    )
    args = vars(parser.parse_args(argv))
    try:
        scenarios = {}
        for name, *errors in args.pop("scenario"):
            if name in scenarios:
                raise ValueError(f"duplicate scenario: {name}")
            scenarios[name] = list(map(float, errors))
        print(
            json.dumps(
                run(Path.cwd(), scenarios, **args), indent=2, sort_keys=True, allow_nan=False
            )
        )
    except (OSError, ValueError) as error:
        print(f"cannot run mark sensitivity: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
