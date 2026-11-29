"""Match native RGB simulation training budgets and normalization between cohorts."""

from __future__ import annotations

import copy
import math
from hashlib import sha256

from kedalion.evidence.canonical import canonical_json_line


def _finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def choose_budget(times, rule, seeds):
    """Choose from the predeclared budgets using elapsed training wall time only."""
    steps, warm = rule["timing_steps"], rule["warmup_steps"]
    candidates = rule["candidates"]
    if (
        type(steps) is not int
        or type(warm) is not int
        or not 0 < warm < steps
        or set(times) != {"compact", "broad"}
        or not candidates
        or any(type(n) is not int or n <= 0 for n in candidates)
        or candidates != sorted(set(candidates), reverse=True)
        or len(seeds) != 3
        or any(type(i) is not int for i in seeds)
        or len(set(seeds)) != len(seeds)
    ):
        raise ValueError("incomplete timing design or repeated seeds")
    for key in (
        "training_ceiling_wall_s",
        "per_process_ceiling_wall_s",
        "reserve_per_process_s",
        "rate_multiplier",
    ):
        if not _finite(rule[key]) or rule[key] <= 0:
            raise ValueError("invalid timing rule")
    rates = {}
    for name, elapsed in times.items():
        if (
            len(elapsed) != steps
            or any(not _finite(t) or t < 0 for t in elapsed)
            or any(b <= a for a, b in zip(elapsed[:-1], elapsed[1:], strict=True))
        ):
            raise ValueError("incomplete or non-increasing update times")
        rates[name] = (elapsed[-1] - elapsed[warm - 1]) / (steps - warm)
    projections = []
    for n in candidates:
        arms = {
            k: rule["reserve_per_process_s"] + rule["rate_multiplier"] * n * rate
            for k, rate in rates.items()
        }
        total = len(seeds) * sum(arms.values())
        projections.append(
            {
                "updates": n,
                "per_arm_projected_wall_s": arms,
                "all_six_wall_s": total,
                "fits": max(arms.values()) <= rule["per_process_ceiling_wall_s"]
                and total <= rule["training_ceiling_wall_s"],
            }
        )
    allowed = [row["updates"] for row in projections if row["fits"]]
    if not allowed:
        raise ValueError("no predeclared update budget fits both cohorts")
    return {"eligible_updates": allowed[0], "per_update_wall_s": rates, "projections": projections}


def common_motion_scale(native_stats, common_stats):
    """Copy the shared 12-axis motion scale while preserving native population metadata."""
    updated = copy.deepcopy(native_stats)
    effective = {}
    changed = []
    for key in ("action", "observation.state"):
        effective[key] = {}
        for field in ("mean", "std"):
            for stats in (native_stats, common_stats):
                values = stats.get(key, {}).get(field)
                if (
                    not isinstance(values, list)
                    or len(values) != 12
                    or any(not _finite(v) or (field == "std" and v < 0) for v in values)
                ):
                    raise ValueError(f"invalid 12-coordinate {key}.{field}")
            value = common_stats[key][field]
            if native_stats[key][field] != value:
                changed.append(f"{key}.{field}")
            updated[key][field] = copy.deepcopy(value)
            effective[key][field] = value
    return updated, {
        "effective_motion_sha256": sha256(canonical_json_line(effective)).hexdigest(),
        "replaced_numeric_fields": changed,
    }
