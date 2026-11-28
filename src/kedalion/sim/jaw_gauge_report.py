"""Measure named jaw-tip spans and place a virtual spherical width gauge in the pinned model."""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np
import yaml

from kedalion.evidence.canonical import canonical_json_line
from kedalion.sim import jaw_gauge
from kedalion.sim.hygiene import ModelSettings
from kedalion.sim.model import file_sha256
from kedalion.sim.replay_index import publish_new
from kedalion.sim.replay_residual_setup import compile_study_model
from kedalion.sim.study_inputs import config_snapshot

CAGE = "configs/sim/cage.yaml"
JOINT_MAP = "configs/bringup/joint_map.yaml"


def _crossings(model, angles, i, diameter):
    def difference(angle):
        return model.tip_geometry(angle)["surface_gaps_m"][i, i] - diameter

    results = []
    for root in jaw_gauge.crossing_angles(angles, difference):
        tips = model.tip_geometry(root)
        a, b = tips["fixed_centers_m"][i], tips["moving_centers_m"][i]
        location = jaw_gauge.tangent_center(
            a, b, tips["fixed_radii_m"][i], tips["moving_radii_m"][i], diameter
        )
        direction = (b - a) / np.linalg.norm(b - a)
        placements = {
            "tangent": location,
            "half_width_toward_moving": location + direction * diameter / 2,
            "full_width_toward_fixed": location - direction * diameter,
            "absent": None,
        }
        probes = {}
        for name, point in placements.items():
            probes[name] = model.probe_gauge(root, point)
            probes[name]["center_m"] = point.tolist() if point is not None else None
        results.append({"angle_rad": root, "probes": probes})
    return results


def study(root, diameter_mm):
    if not math.isfinite(diameter_mm) or diameter_mm <= 0:
        raise ValueError("gauge diameter must be positive and finite in mm")
    diameter = diameter_mm / 1000
    with config_snapshot(root, (CAGE, JOINT_MAP)) as (snap, hashes):
        settings = ModelSettings.from_yaml(snap / CAGE)
        angular_step = yaml.safe_load((snap / JOINT_MAP).read_text())["encoder_step_deg"]
        model, provenance = compile_study_model(
            root / settings.xml,
            settings,
            loader=lambda path: jaw_gauge.GaugeModel(path, diameter_m=diameter),
        )
        angles = jaw_gauge.angle_grid(*model.jaw_range, math.radians(angular_step))
        samples = []
        for angle in angles:
            geometry = model.tip_geometry(angle)
            samples.append(
                {"angle_rad": float(angle), **{k: v.tolist() for k, v in geometry.items()}}
            )
        spans = np.asarray([row["surface_gaps_m"] for row in samples])
        pairs = [
            {
                "tip_number": i + 1,
                "sampled_increasing_intervals": int(np.sum(np.diff(spans[:, i, i]) > 0)),
                "sampled_decreasing_intervals": int(np.sum(np.diff(spans[:, i, i]) < 0)),
                "sampled_equal_intervals": int(np.sum(np.diff(spans[:, i, i]) == 0)),
                "crossings": _crossings(model, angles, i, diameter),
            }
            for i in range(3)
        ]
        return {
            "schema_id": "kedalion.model-jaw-width.v1",
            "scope": "SIMULATION_ONLY",
            "deployment_permission": "NONE",
            "model": provenance,
            "config_sha256": hashes,
            "source_sha256": {
                "geometry": file_sha256(jaw_gauge.__file__),
                "report": file_sha256(__file__),
            },
            "diameter_mm": diameter_mm,
            "encoder_step_deg": angular_step,
            "jaw_range_rad": list(model.jaw_range),
            "min_sampled_surface_gaps_m": spans.min(axis=0).tolist(),
            "max_sampled_surface_gaps_m": spans.max(axis=0).tolist(),
            "samples": samples,
            "pairs": pairs,
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--diameter-mm", type=float, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.out.exists() or args.out.is_symlink():
            raise ValueError("choose an unused output path")
        report = study(args.root, args.diameter_mm)
        publish_new(args.out, canonical_json_line(report))
    except (OSError, ValueError) as exc:
        print(f"Jaw gauge study refused: {exc}", file=sys.stderr)
        return 2
    print(f"Recorded {len(report['samples'])} model configurations")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
