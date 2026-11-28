"""Only truly constant generated channels with zero native SD may receive the control mean."""

import copy
import math

import numpy as np
import pytest

from kedalion.evidence.canonical import canonical_json_bytes


def inputs(offset=0):
    q = np.float32(2.7891299724578857 + offset)
    wrong = np.nextafter(np.nextafter(q, np.float32(np.inf)), np.float32(np.inf))
    # Each native two-arm row has a real adjacent-float32 transition on axis 1.
    adjacent = np.nextafter(q, np.float32(np.inf))
    a = np.tile(np.arange(12, dtype=np.float32), (7, 1))
    a[:, 0] = q
    a[:, 1] = q
    a[-1, 1] = adjacent
    stats = {"other": {"extra": ["preserved"]}}
    rows = []
    for i, v in enumerate(a):
        rows.append({"index": i, "action": v.tolist(), "observation.state": v.tolist()})
    for k in ("action", "observation.state"):
        stats[k] = {
            "mean": a[0].astype(float).tolist(),
            "std": [0.0] * 12,
            "min": a.min(0).tolist(),
            "max": a.max(0).tolist(),
            "count": [len(a)],
        }
        stats[k]["mean"][0] = float(wrong)
        stats[k]["mean"][1] = float(wrong)
        # Native SD nonzero on an exactly constant coordinate is visible and unaltered.
        stats[k]["mean"][2] = 9.0
        stats[k]["std"][2] = 3.0
    return rows, stats


@pytest.mark.parametrize("offset", [0, 8, -4])
def test_exact_constant_zero_sd_normalizes_to_zero_after_translating_values(offset):
    from kedalion.bringup.synthetic_constant_stats import inspect_stats

    rows, stats = inputs(offset)
    old = copy.deepcopy(stats)
    corrected, report = inspect_stats(rows, stats, 1.0e-8)
    assert canonical_json_bytes(old) == canonical_json_bytes(stats)
    assert corrected["other"] == stats["other"]
    for k in ("action", "observation.state"):
        assert report[k]["changed_axes"] == ["left_shoulder_pan.pos"]
        a = report[k]["axes"][0]
        assert a["native_normalized_mean_abs"] > 0
        assert a["control_normalized_mean_abs"] == 0
        assert corrected[k]["mean"][0] == rows[0][k][0] and corrected[k]["std"] == stats[k]["std"]
        assert a["distinct_float32_patterns"] == 1 and a["reference_sd"] == 0
        for other in ("count", "min", "max"):
            assert corrected[k][other] == stats[k][other]


def test_adjacent_float32_and_constant_positive_sd_remain_untouched():
    from kedalion.bringup.synthetic_constant_stats import inspect_stats

    rows, stats = inputs()
    corrected, rep = inspect_stats(rows, stats, 1e-8)
    for k in ("action", "observation.state"):
        a = rep[k]["axes"][1]
        assert a["distinct_float32_patterns"] == 2 and a["reference_sd"] > 0
        assert a["classification"] == "NONCONSTANT"
        assert corrected[k]["mean"][1] == stats[k]["mean"][1]
        b = rep[k]["axes"][2]
        assert b["classification"] == "CONSTANT_NONZERO_NATIVE_SD" and corrected[k]["mean"][2] == 9
        ref = math.fsum(r[k][1] for r in rows) / len(rows)
        assert a["reference_mean"] == ref
        assert a["reference_sd"] == pytest.approx(
            math.sqrt(math.fsum((r[k][1] - ref) ** 2 for r in rows) / len(rows))
        )


@pytest.mark.parametrize(
    "changed",
    [
        "count",
        "duplicate",
        "nan_observation",
        "negative_std",
        "missing_mean",
        "nonfinite_eps",
        "bool_index",
    ],
)
def test_invalid_source_values_or_statistics_refuse(changed):
    from kedalion.bringup.synthetic_constant_stats import inspect_stats

    rows, stats = inputs()
    eps = 1e-8
    if changed == "count":
        stats["action"]["count"] = [8]
    if changed == "duplicate":
        rows[1]["index"] = 0
    if changed == "bool_index":
        rows[0]["index"] = False
    if changed == "nan_observation":
        rows[-1]["observation.state"][-1] = float("nan")
    if changed == "negative_std":
        stats["action"]["std"][0] = -1
    if changed == "missing_mean":
        stats["action"]["mean"].pop()
    if changed == "nonfinite_eps":
        eps = float("inf")
    with pytest.raises(ValueError):
        inspect_stats(rows, stats, eps)
