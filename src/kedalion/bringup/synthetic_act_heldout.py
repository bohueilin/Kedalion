"""Score open-loop original held-out action chunks from the synthetic two-arm video study."""

from __future__ import annotations

import argparse
import io
from pathlib import Path

import numpy as np

from kedalion.bringup.stage_a_lineage import _document
from kedalion.bringup.synthetic_relative_readback import DATA_COLUMNS, _parquet_rows
from kedalion.bringup.synthetic_train_cohort import CAMERAS, SCHEMA
from kedalion.bringup.training_view import _read
from kedalion.bringup.update_journal import _digest, _natural
from kedalion.bringup.update_vision import _file, _one_shard
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.evidence.sidecar_bus import MOTOR_NAMES

KEYS = ("observation.state", *("observation.images." + n for n in CAMERAS))
ORDER = [f"{arm}_{m}.pos" for arm in ("left", "right") for m in MOTOR_NAMES]
METHODS = ("initial", "initial_swap", "trained", "trained_swap")


def _check(ok, msg):
    if not ok:
        raise ValueError(msg)


def heldout_inputs(item, *, swap):
    _check(all(k in item for k in KEYS), "missing configured held-out input")
    inputs = {k: item[k] for k in KEYS}
    if swap:
        a, b = KEYS[1:3]
        inputs[a], inputs[b] = inputs[b], inputs[a]
    return inputs


def baselines(rows, train_mean, horizon):
    _check(type(horizon) is int and horizon >= 1, "invalid chunk horizon")
    mean = np.asarray(train_mean, dtype=np.float64)
    states = np.asarray([r["observation.state"] for r in rows], dtype=np.float64)
    _check(
        mean.shape == (12,)
        and states.shape == (len(rows), 12)
        and np.isfinite(mean).all()
        and np.isfinite(states).all(),
        "missing original baseline vectors",
    )
    return {
        "persistence": np.broadcast_to(states[:, None, :], (len(rows), horizon, 12)),
        "train_mean": np.broadcast_to(mean, (len(rows), horizon, 12)),
    }


def _episodes(rows):
    eps = {}
    groups = {}
    seen = set()
    for i, r in enumerate(rows):
        native, t, ep, g, d = (
            r[k]
            for k in (
                "episode_index",
                "frame_index",
                "simulation.source_episode",
                "simulation.group",
                "simulation.direction",
            )
        )
        _check(
            all(_natural(k) for k in (native, t, ep, g, r["index"], r["simulation.source_frame"]))
            and type(d) is int
            and d in (-1, 1)
            and r["index"] == i
            and r["simulation.source_frame"] == t,
            "invalid held-out source or native index",
        )
        if native == len(eps):
            _check(t == 0 and ep not in seen, "duplicate original episode or missing first frame")
            eps[native] = (ep, g, d, [])
            seen.add(ep)
            groups.setdefault(g, []).append(d)
        _check(
            native == len(eps) - 1 and eps[native][:3] == (ep, g, d) and t == len(eps[native][3]),
            "non-contiguous or crossed held-out episode",
        )
        eps[native][3].append(i)
    _check(
        eps and all(sorted(d) == [-1, 1] for d in groups.values()),
        "held-out split needs both directions of each original group",
    )
    return {ep: idx for ep, _, _, idx in eps.values()}, sorted(groups)


def _mae(errors):
    if not errors:
        return {"frames": 0, "joint_mae": None, "proximal_mae_deg": None, "jaw_mae_pct": None}
    error = np.concatenate(errors, axis=0)
    mean = error.mean(axis=0, dtype=np.float64)
    return {
        "frames": len(error),
        "joint_mae": dict(zip(ORDER, mean.tolist(), strict=True)),
        "proximal_mae_deg": {"left": float(mean[:3].mean()), "right": float(mean[6:9].mean())},
        "jaw_mae_pct": {"left": float(mean[5]), "right": float(mean[11])},
    }


def score_predictions(rows, predictions):
    episodes, groups = _episodes(rows)
    target = np.asarray([r["action"] for r in rows], dtype=np.float64)
    _check(
        target.shape == (len(rows), 12) and np.isfinite(target).all() and predictions,
        "missing held-out targets or predictions",
    )
    horizons = set()
    result = {}
    for method, value in predictions.items():
        pred = np.asarray(value, dtype=np.float64)
        _check(
            pred.ndim == 3
            and pred.shape[0] == len(rows)
            and pred.shape[1] > 0
            and pred.shape[2] == 12
            and np.isfinite(pred).all(),
            "wrong shape or nonfinite open-loop prediction",
        )
        horizons.add(pred.shape[1])
        _check(len(horizons) == 1, "conditions need equal horizons")
        all_errors = [[] for _ in range(pred.shape[1])]
        each = {}
        for ep, idx in episodes.items():
            scores = []
            for h, values in enumerate(all_errors):
                count = len(idx) - h
                err = []
                if count > 0:
                    err.append(np.abs(pred[idx[:count], h, :] - target[idx[h:]]))
                    values.extend(err)
                scores.append(_mae(err))
            each[str(ep)] = scores
        result[method] = {"all": [_mae(items) for items in all_errors], "by_source_episode": each}
    return {
        "scope": "SIMULATION_ONLY",
        "motion_order": ORDER,
        "original_groups": groups,
        "source_episodes": list(episodes),
        "conditions": result,
    }


def score_archive(video, video_sha256, cohort, cohort_sha256, run, run_sha256):
    ed = _document(video / "video.json", video_sha256)
    c = _document(cohort, cohort_sha256)
    refs = _document(run / "predictions.json", run_sha256)
    _check(
        ed.get("schema_id") == "kedalion.synthetic-relative-video.v1"
        and c.get("schema_id") == SCHEMA
        and refs.get("schema_id") == "kedalion.synthetic-relative-act-predictions.v1"
        and refs.get("scope") == c.get("scope") == ed.get("scope") == "SIMULATION_ONLY"
        and ed.get("view_order") == list(CAMERAS)
        and refs.get("configured_input_keys") == list(KEYS)
        and refs.get("video_sha256") == c.get("video_sha256") == video_sha256
        and refs.get("cohort_sha256") == cohort_sha256
        and all(
            _digest(refs.get(k))
            for k in ("initial_members_sha256", "checkpoint_inventory_sha256", "design_sha256")
        ),
        "held-out predictions, input contract and pinned synthetic cohort differ",
    )
    held = ed["partitions"]["held_out"]
    pins = held["files"]
    shard = _one_shard(pins, "data/")
    rows = _parquet_rows(_file(video / "held_out", shard, pins), DATA_COLUMNS, frames=True)
    _check(len(rows) == c["held_out"]["frames"] == held["frames"], "held-out row count differs")
    ids = [[r[k] for k in ("simulation.source_episode", "simulation.source_frame")] for r in rows]
    _check(
        refs["original_source_frames"] == ids,
        "predictions do not follow the original held-out frame order",
    )
    raw = _read(run / "predictions.npz")
    _check(sha256_hex(raw) == refs["archive_sha256"], "original prediction tensor archive differs")
    with np.load(io.BytesIO(raw), allow_pickle=False) as file:
        _check(
            set(file.files) == set(METHODS), "missing original or swapped-view prediction condition"
        )
        preds = {key: file[key] for key in METHODS}
    _check(
        all(v.dtype == np.float32 for v in preds.values()), "expected native float32 output actions"
    )
    horizon = refs["chunk_size"]
    _check(
        type(horizon) is int
        and horizon > 0
        and all(p.shape == (len(rows), horizon, 12) for p in preds.values()),
        "native prediction dimensions differ",
    )
    stats = _document(video / "train/meta/stats.json", c["stats_sha256"])
    _check(
        c["stats_sha256"] == ed["partitions"]["train"]["files"]["meta/stats.json"],
        "training mean source differs",
    )
    result = score_predictions(rows, preds | baselines(rows, stats["action"]["mean"], horizon))
    _check(
        result["original_groups"] == c["held_out"]["original_groups"]
        and result["source_episodes"] == c["held_out"]["source_episodes"]
        and not set(c["training"]["original_groups"]) & set(result["original_groups"]),
        "unexpected held-out groups",
    )
    return result | {
        "schema_id": "kedalion.synthetic-relative-act-heldout-scores.v1",
        "video_sha256": video_sha256,
        "cohort_sha256": cohort_sha256,
        "prediction_receipt_sha256": run_sha256,
        "train_stats_sha256": c["stats_sha256"],
        "original_held_out_parquet_sha256": pins[shard],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ("video", "cohort", "run", "out"):
        parser.add_argument("--" + k, type=Path, required=True)
    for k in ("video-sha256", "cohort-sha256", "run-sha256"):
        parser.add_argument("--" + k, required=True)
    args = vars(parser.parse_args(argv))
    out = args.pop("out")
    try:
        report = score_archive(**args)
        with out.open("xb") as f:
            f.write(canonical_json_line(report))
        print("Scored original held-out episodes", report["source_episodes"])
        return 0
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"held-out replay refused: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
