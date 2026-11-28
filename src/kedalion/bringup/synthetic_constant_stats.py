"""Inspect generated native normalization and construct a separate constant-mean study control."""

from __future__ import annotations

import argparse
import copy
import math
import tempfile
from pathlib import Path

import numpy as np

from kedalion.bringup.stage_a_lineage import _document
from kedalion.bringup.synthetic_train_cohort import SCHEMA
from kedalion.bringup.training_view import _path, _publish
from kedalion.bringup.update_normalization import CONFIG, F32, FIELDS, _processor
from kedalion.bringup.update_vision import _file, _one_shard, _table_rows
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.evidence.sidecar_bus import MOTOR_NAMES

ORDER = [f"{arm}_{m}.pos" for arm in ("left", "right") for m in MOTOR_NAMES]


def _need(ok, msg):
    if not ok:
        raise ValueError(msg)


def _axis(values, native_mean, native_sd, eps):
    # Reference numbers come from original binary32 samples promoted to binary64.
    # math.fsum avoids float32 reduction drift on repeated identical observations.
    ref = math.fsum(float(x) for x in values) / len(values)
    sd = math.sqrt(math.fsum((float(x) - ref) ** 2 for x in values) / len(values))
    constant = bool((values == values[0]).all())
    original = np.float32(native_mean)
    denominator = np.float32(native_sd) + eps
    _need(
        np.isfinite(original) and np.isfinite(denominator) and denominator > 0,
        "invalid native float32 constants",
    )
    corrected = float(values[0]) if constant and native_sd == 0 else native_mean
    with np.errstate(over="ignore"):
        prior = np.divide(np.subtract(values, original, dtype=F32), denominator, dtype=F32)
        control = np.divide(
            np.subtract(values, np.float32(corrected), dtype=F32), denominator, dtype=F32
        )
    _need(
        np.isfinite(prior).all() and np.isfinite(control).all(),
        "nonfinite normalized native coordinates",
    )
    changed = original != np.float32(corrected)
    if not constant:
        classification = "NONCONSTANT"
    elif native_sd != 0:
        classification = "CONSTANT_NONZERO_NATIVE_SD"
    elif changed:
        classification = "CONSTANT_ZERO_SD_MEAN_DIFFERS"
    else:
        classification = "CONSTANT_ZERO_SD_MATCHES"
    return corrected if changed else native_mean, {
        "classification": classification,
        "changed": bool(changed),
        "distinct_float32_patterns": int(np.unique(values.view("<u4")).size),
        "samples": len(values),
        "reference_mean": ref,
        "reference_sd": sd,
        "minimum": float(values.min()),
        "maximum": float(values.max()),
        "native_mean": native_mean,
        "native_sd": native_sd,
        "native_mean_float32": float(original),
        "control_mean_float32": float(np.float32(corrected)),
        "native_normalized_mean_abs": math.fsum(float(abs(v)) for v in prior) / len(values),
        "control_normalized_mean_abs": math.fsum(float(abs(v)) for v in control) / len(values),
        "native_normalized_max_abs": float(np.max(np.abs(prior))),
        "control_normalized_max_abs": float(np.max(np.abs(control))),
    }


def inspect_stats(rows, stats, eps):
    _need(
        isinstance(eps, (float, np.floating))
        and math.isfinite(eps)
        and 0 < eps <= np.finfo(F32).max
        and np.float32(eps) > 0,
        "invalid processor epsilon",
    )
    _need(
        rows and all(type(r["index"]) is int and r["index"] == i for i, r in enumerate(rows)),
        "missing or duplicate original frame",
    )
    fixed = copy.deepcopy(stats)
    report = {}
    for field in FIELDS:
        config = stats[field]
        _need(config.get("count") == [len(rows)], "incorrect partition statistics count")
        for k in ("mean", "std"):
            vals = config[k]
            _need(
                isinstance(vals, list)
                and len(vals) == len(ORDER)
                and all(
                    type(v) in (int, float) and math.isfinite(v) and abs(v) <= np.finfo(F32).max
                    for v in vals
                ),
                "invalid stored native mean or deviation",
            )
        _need(all(v >= 0 for v in config["std"]), "negative native deviation")
        a = np.asarray([r[field] for r in rows], dtype=F32)
        _need(
            a.shape == (len(rows), len(ORDER)) and np.isfinite(a).all(),
            "invalid original binary32 coordinates",
        )
        axes = []
        changed = []
        for i, name in enumerate(ORDER):
            mean, result = _axis(a[:, i], config["mean"][i], config["std"][i], np.float32(eps))
            if result["changed"]:
                fixed[field]["mean"][i] = mean
                changed.append(name)
            axes.append(result | {"motor": name})
        report[field] = {"changed_axes": changed, "axes": axes}
    return fixed, report


def prepare_control(plan, plan_sha256, video, cohort, inventory, checkpoint, out):
    spec = _document(plan, plan_sha256)
    _need(
        spec.get("schema_id") == "kedalion.synthetic-constant-channel-comparison.v1"
        and spec.get("scope") == "SIMULATION_ONLY",
        "expected the generated constant-channel control plan",
    )
    ed = _document(video / "video.json", spec["video_sha256"])
    sel = _document(cohort, spec["baseline_training_cohort_sha256"])
    _need(
        ed.get("schema_id") == "kedalion.synthetic-relative-video.v1"
        and sel.get("schema_id") == SCHEMA
        and ed.get("scope") == sel.get("scope") == spec["scope"]
        and sel.get("video_sha256") == spec["video_sha256"],
        "wrong native video or original synthetic cohort",
    )
    pins = ed["partitions"]["train"]["files"]
    _need(
        pins == sel["source_files"] and pins["meta/stats.json"] == sel["stats_sha256"],
        "train source digest differs",
    )
    inv = _document(inventory, spec["baseline_checkpoint_inventory_sha256"])
    _need(
        len(inv) == 1 and all(k.isdigit() for k in inv), "expected one numeric reference checkpoint"
    )
    members = next(iter(inv.values()))
    eps, _ = _processor(_document(checkpoint / CONFIG, members[CONFIG]), members)
    shard = _one_shard(pins, "data/")
    rows = _table_rows(
        _file(video / "train", shard, pins), ["index", "episode_index", "frame_index", *FIELDS]
    )
    _need(
        len(rows) == sel["training"]["frames"]
        and sorted(set(r["episode_index"] for r in rows)) == sel["selected_episode_ids"],
        "original training population differs",
    )
    stats = _document(video / "train/meta/stats.json", sel["stats_sha256"])
    corrected, axes = inspect_stats(rows, stats, eps)
    data = canonical_json_line(corrected)
    report = {
        "scope": spec["scope"],
        "schema_id": "kedalion.synthetic-constant-channel-report.v1",
        "plan_sha256": plan_sha256,
        "video_sha256": spec["video_sha256"],
        "cohort_sha256": spec["baseline_training_cohort_sha256"],
        "source_parquet_sha256": pins[shard],
        "original_stats_sha256": sel["stats_sha256"],
        "working_copy_stats_sha256": sha256_hex(data),
        "processor_config_sha256": members[CONFIG],
        "epsilon_float32": float(eps),
        "frames": len(rows),
        "original_groups": sel["training"]["original_groups"],
        "fields": axes,
    }
    out = _path(out)
    if out.exists():
        raise FileExistsError(out)
    _need(
        out.parent.is_dir()
        and all(not out.is_relative_to(_path(folder)) for folder in (video, checkpoint)),
        "choose a fresh control directory outside the original evidence",
    )
    with tempfile.TemporaryDirectory(dir=out.parent) as work:
        stage = Path(work) / "control"
        stage.mkdir()
        (stage / "working-stats.json").write_bytes(data)
        (stage / "diagnosis.json").write_bytes(canonical_json_line(report))
        _publish(stage, out)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ("plan", "video", "cohort", "inventory", "checkpoint", "out"):
        parser.add_argument("--" + k, type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    try:
        r = prepare_control(**vars(parser.parse_args(argv)))
        print({k: v["changed_axes"] for k, v in r["fields"].items()})
        return 0
    except (ValueError, OSError, KeyError) as e:
        parser.exit(2, f"statistic comparison refused: {e}\n")


if __name__ == "__main__":
    raise SystemExit(main())
