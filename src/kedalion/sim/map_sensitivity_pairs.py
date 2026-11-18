"""Pair planted map trials on the capture and independent audit postures (D-P/D-Q)."""

import argparse
import json
import math
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

from kedalion.evidence.canonical import sha256_hex, strict_json_loads

POINTS = {
    "gripperframe",
    *(f"{jaw}_jaw_sph_tip{i}" for jaw in ("fixed", "moving") for i in (1, 2, 3)),
    *(f"camera_box{box}_corner{i}" for box in (1, 2) for i in range(8)),
}
ERROR_FIELDS = {"noise_sd_mm_per_axis", "shared_translation_mm"}


def _finite_nonnegative(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def _inputs(report):
    if (
        report["schema_id"] != "kedalion.joint-map-sensitivity.v1"
        or report["scope"] != "SIMULATION_ONLY"
    ):
        raise ValueError("expected a synthetic joint-map sensitivity report")
    model = report["model"]
    error_model = {k: model[k] for k in ERROR_FIELDS}
    if not _finite_nonnegative(error_model["noise_sd_mm_per_axis"]) or not (
        isinstance(model["shared_translation_mm"], list)
        and len(model["shared_translation_mm"]) == 3
        and all(
            type(v) in (float, int) and math.isfinite(v) for v in model["shared_translation_mm"]
        )
    ):
        raise ValueError("invalid source noise model")
    reference = report["reference_mm"]
    if not _finite_nonnegative(reference) or not reference > 0:
        raise ValueError("invalid comparison reference")
    rows = report["trial_results"]
    if not isinstance(rows, list) or not rows:
        raise ValueError("expected recorded trials")
    refused = Counter()
    accepted = eligible = 0
    for i, row in enumerate(rows):
        if type(row["trial"]) is not int or row["trial"] != i or type(row["eligible"]) is not bool:
            raise ValueError("trial indices and eligibility must describe the original series")
        for name in ("capture_posture_sha256", "audit_posture_sha256", "measured_xyz_sha256"):
            if not re.fullmatch(r"[a-f0-9]{64}", row[name]):
                raise ValueError("trial lacks its original sample digests")
        eligible += int(row["eligible"])
        audit = row["audit_max_mm"]
        if row["acceptance"] == "accepted":
            if not row["eligible"] or row["reason"] is not None or not isinstance(audit, dict):
                raise ValueError("accepted trial has invalid eligibility or audit")
            if set(audit) != POINTS or not all(_finite_nonnegative(v) for v in audit.values()):
                raise ValueError("accepted trial needs all model landmark maxima")
            accepted += 1
        elif row["acceptance"] == "refused" and isinstance(row["reason"], str) and audit is None:
            refused[row["reason"]] += 1
        else:
            raise ValueError("invalid refused trial or audit")
    expected = {
        "requested": len(rows),
        "eligible": eligible,
        "accepted": accepted,
        "refused_by_reason": dict(refused),
    }
    if report["counts"] != expected:
        raise ValueError("reported totals disagree with the recorded trials")
    return rows, error_model, {k: v for k, v in model.items() if k not in ERROR_FIELDS}


def compare(first, second):
    left, error_a, model_a = _inputs(first)
    right, error_b, model_b = _inputs(second)
    ref = first["reference_mm"]
    if (
        first["seed"] != second["seed"]
        or model_a != model_b
        or ref != second["reference_mm"]
        or len(left) != len(right)
    ):
        raise ValueError("different seeds, model, code, reference or trial counts cannot be paired")
    outcomes = dict.fromkeys(("both_accepted", "only_first", "only_second", "both_refused"), 0)
    pairs = []
    deltas = []
    above = below = 0
    for a, b in zip(left, right, strict=True):
        if any(
            a[k] != b[k]
            for k in ("poses", "capture_posture_sha256", "audit_posture_sha256", "eligible")
        ):
            raise ValueError(f"trial {a['trial']} does not share capture, audit and eligibility")
        if error_a == error_b and a["measured_xyz_sha256"] != b["measured_xyz_sha256"]:
            raise ValueError(
                f"trial {a['trial']} has different measurement draws under identical inputs"
            )
        aa, bb = a["audit_max_mm"], b["audit_max_mm"]
        change = None
        if aa is not None and bb is not None:
            outcome = "both_accepted"
            low, high = max(aa.values()), max(bb.values())
            change = high - low
            deltas.append(change)
            above += int(low <= ref < high)
            below += int(high <= ref < low)
        elif aa is not None:
            outcome = "only_first"
        elif bb is not None:
            outcome = "only_second"
        else:
            outcome = "both_refused"
        outcomes[outcome] += 1
        pairs.append({"trial": a["trial"], "outcome": outcome, "delta_worst_mm": change})
    return {
        "schema_id": "kedalion.joint-map-sensitivity-pairs.v1",
        "scope": "SIMULATION_ONLY",
        "seed": first["seed"],
        "reference_mm": ref,
        "first_error_model": error_a,
        "second_error_model": error_b,
        "outcomes": outcomes,
        "accepted_intersection": {
            "n_trials": len(deltas),
            "median_delta_worst_mm": statistics.median(deltas) if deltas else None,
            "crossed_above_reference": above,
            "crossed_to_or_below_reference": below,
        },
        "pairs": pairs,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    args = parser.parse_args(argv)
    try:
        a, b = args.first.read_bytes(), args.second.read_bytes()
        result = compare(strict_json_loads(a), strict_json_loads(b))
        result["source_sha256"] = {"first": sha256_hex(a), "second": sha256_hex(b)}
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, TypeError, KeyError, ValueError, OverflowError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
