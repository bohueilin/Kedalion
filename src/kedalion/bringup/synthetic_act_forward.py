"""Reconstruct synthetic ACT forward tensors from original motion, video and processor bytes."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from kedalion.bringup.stage_a_lineage import _document
from kedalion.bringup.synthetic_train_cohort import CAMERAS, select_cohort
from kedalion.bringup.training_view import _read
from kedalion.bringup.update_journal import audit_journal, validate_context
from kedalion.bringup.update_normalization import CONFIG, F32, FIELDS, _expected, _processor, _scale
from kedalion.bringup.update_vision import (
    MEAN,
    STD,
    TRAIN_CONFIG,
    _decode_media,
    _file,
    _one_shard,
    _table_rows,
)
from kedalion.evidence.canonical import (
    canonical_json_bytes,
    canonical_json_line,
    sha256_hex,
    strict_json_loads,
)

IMAGE_KEYS = tuple("observation.images." + k for k in CAMERAS)


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def checked_inputs(train, cohort, context):
    dataset, policy = train["dataset"], train["policy"]
    _require(
        dataset["repo_id"] == cohort["training"]["repo_id"]
        and dataset["episodes"] == cohort["selected_episode_ids"] == context["selected_episodes"],
        "training split or episode inclusion differs",
    )
    _require(
        dataset["video_backend"] == "pyav"
        and dataset["return_uint8"] is False
        and dataset["use_imagenet_stats"] is True
        and dataset["streaming"] is False
        and dataset["image_transforms"]["enable"] is False
        and policy["type"] == "act"
        and policy["device"] == "cpu"
        and policy["n_obs_steps"] == 1
        and policy["use_vae"] is False
        and train["num_workers"] == 0
        and train["rename_map"] == {}
        and train["batch_size"] == context["batch_size"]
        and policy["chunk_size"] == context["chunk_size"],
        "unsupported synthetic CPU ACT input pipeline",
    )
    features = policy["input_features"]
    _require(
        cohort["camera_keys"] == list(IMAGE_KEYS)
        and set(features) == {*IMAGE_KEYS, "observation.state"}
        and features["observation.state"] == {"type": "STATE", "shape": [12]}
        and all(
            features[k]["type"] == "VISUAL"
            and len(features[k]["shape"]) == 3
            and features[k]["shape"][0] == 3
            for k in IMAGE_KEYS
        )
        and policy["output_features"] == {"action": {"type": "ACTION", "shape": [12]}},
        "unexpected configured input or output features",
    )
    return features


def compare_saved(saved, stats):
    expected = {
        key + "." + attr: np.asarray(stats[key][attr], dtype=F32)
        for key in FIELDS
        for attr in ("mean", "std")
    }
    for k in IMAGE_KEYS:
        expected[k + ".mean"] = MEAN
        expected[k + ".std"] = STD
    for name, arr in expected.items():
        val = saved.get(name)
        _require(
            isinstance(val, np.ndarray)
            and val.dtype == F32
            and val.shape == arr.shape
            and val.tobytes() == arr.tobytes(),
            f"saved processor values differ from independent dataset/preset: {name}",
        )
    return len(expected)


def compare_batch(rows, originals, stats, pixels, eps, observed):
    expected = _expected(rows, originals, _scale(stats, eps))
    mask = np.asarray([r["action_is_pad"] for r in rows], dtype=np.bool_)
    expected["action_is_pad"] = (sha256_hex(mask.tobytes()), list(mask.shape))
    for cam in IMAGE_KEYS:
        raw = np.stack([pixels[r["index"]][cam].transpose(2, 0, 1) for r in rows])
        _require(
            raw.dtype == np.uint8 and raw.ndim == 4 and raw.shape[1] == 3,
            "expected RGB24 source pixels",
        )
        values = np.divide(raw.astype(F32), np.float32(255), dtype=F32)
        normed = np.divide(
            np.subtract(values, MEAN, dtype=F32), np.add(STD, eps, dtype=F32), dtype=F32
        )
        expected[cam] = (sha256_hex(normed.tobytes(order="C")), list(normed.shape))
    result = {}
    for name, (digest, shape) in expected.items():
        tensor = observed.get(name, {})
        dtype = "torch.bool" if name == "action_is_pad" else "torch.float32"
        result[name] = {
            "matches": tensor.get("sha256") == digest
            and tensor.get("dtype") == dtype
            and tensor.get("shape") == shape,
            "expected_sha256": digest,
            "observed_sha256": tensor.get("sha256"),
            "shape": shape,
            "dtype": dtype,
        }
    return result


def _pixels(folder, pins, receipts):
    files = {}
    frames = {}
    for row in receipts:
        idx = row["native_index"]
        frame = {}
        for name in CAMERAS:
            ref = row["images"][name]
            file = ref["file"]
            _require(
                file.startswith("videos/observation.images." + name + "/"),
                "wrong named video binding",
            )
            if file not in files:
                decoded = _decode_media(_file(folder, file, pins))
                index = {
                    (pts, base.numerator, base.denominator): px
                    for pts, base, px in decoded["frames"]
                }
                _require(len(index) == len(decoded["frames"]), "duplicate presentation timestamps")
                files[file] = index
            v = files[file].get((ref["pts"], *ref["time_base"]))
            _require(
                v is not None
                and v.dtype == np.uint8
                and sha256_hex(v.tobytes()) == ref["rgb24_sha256"],
                "decoded observation differs from original native readback",
            )
            frame["observation.images." + name] = v
        _require(idx not in frames, "duplicate original decoded native index")
        frames[idx] = frame
    return frames


def audit_forwards(
    video,
    video_sha256,
    readback,
    readback_sha256,
    segment,
    context_sha256,
    journal_sha256,
    inventory_sha256,
    checkpoint,
):
    from safetensors.numpy import load

    cohort = select_cohort(video, video_sha256, readback, readback_sha256)
    checked = _document(readback, readback_sha256)
    ctx = _document(segment / "expected-context.json", context_sha256)
    validate_context(ctx)
    selected = _document(segment / "selected-view.json", ctx["selected_view_sha256"])
    _require(
        canonical_json_bytes(selected) == canonical_json_bytes(cohort),
        "synthetic cohort changed after training",
    )
    inventory = _document(segment / "checkpoints.json", inventory_sha256)
    names = [n for n in inventory if n.isascii() and n.isdigit() and int(n) == ctx["end_step"]]
    _require(len(names) == 1, "missing or ambiguous final numeric checkpoint")
    members = inventory[names[0]]
    train = _document(checkpoint / TRAIN_CONFIG, members[TRAIN_CONFIG])
    features = checked_inputs(train, cohort, ctx)
    cfg = _document(checkpoint / CONFIG, members[CONFIG])
    eps, state = _processor(cfg, members)
    norm = cfg["steps"][-1]["config"]
    _require(
        norm["norm_map"]["VISUAL"] == "MEAN_STD"
        and all(norm["features"][k] == v for k, v in features.items())
        and (
            norm.get("normalize_observation_keys") is None
            or set(features).issubset(norm["normalize_observation_keys"])
        ),
        "processor excludes configured synthetic features",
    )
    pins = cohort["source_files"]
    root = video / "train"
    stats = _document(root / "meta/stats.json", cohort["stats_sha256"])
    saved = _file(checkpoint, "pretrained_model/" + state["filename"], members)
    stat_count = compare_saved(load(saved), stats)
    shard = _one_shard(pins, "data/")
    _require(pins[shard] == ctx["original_parquet_sha256"], "synthetic original data pin differs")
    frame_rows = _table_rows(
        _file(root, shard, pins), ["index", "episode_index", "frame_index", *FIELDS]
    )
    journal = audit_journal(segment / "journal.jsonl", ctx, frame_rows)
    _require(journal["journal_sha256"] == journal_sha256, "journal pin differs")
    raw = _read(segment / "journal.jsonl")
    _require(sha256_hex(raw) == journal_sha256, "journal changed during reconstruction")
    origins = {r["index"]: r for r in frame_rows}
    images = checked["partitions"]["train"]["frames"]
    px = _pixels(root, pins, images)
    _require(sorted(px) == list(range(len(frame_rows))), "incomplete decoded training frames")
    coverage = {r["step"]: r for r in journal["updates"]}
    results = []
    all_matches = 0
    used = set()
    used_groups = set()
    for line in raw.split(b"\n")[:-1]:
        event = strict_json_loads(line)
        if event["kind"] != "update" or "forward_enter" not in event["witness"]["events"]:
            continue
        u = coverage[event["step"]]
        rows = u["rows"]
        comparisons = compare_batch(
            rows, origins, stats, px, eps, event["witness"]["forward_tensors"]
        )
        all_matches += sum(v["matches"] for v in comparisons.values())
        source = []
        for row in rows:
            i = row["index"]
            s = images[i]
            used.add(i)
            used_groups.add(s["group"])
            source.append(
                {
                    "native_index": i,
                    "source_episode": s["source_episode"],
                    "source_frame": s["source_frame"],
                    "group": s["group"],
                    "direction": s["direction"],
                    "target_global_ids": row["target_global_ids"],
                    "action_is_pad": row["action_is_pad"],
                }
            )
        results.append(
            {
                "step": u["step"],
                "update_status": u["status"],
                "original_frames": source,
                "tensors": comparisons,
            }
        )
    observed = len(results)
    return {
        "scope": "SIMULATION_ONLY",
        "schema_id": "kedalion.synthetic-rgb-act-forward-report.v1",
        "journal_status": journal["status"],
        "video_sha256": video_sha256,
        "readback_sha256": readback_sha256,
        "context_sha256": context_sha256,
        "journal_sha256": journal_sha256,
        "checkpoint_inventory_sha256": inventory_sha256,
        "source_parquet_sha256": pins[shard],
        "train_stats_sha256": cohort["stats_sha256"],
        "saved_normalizer_sha256": state["sha256"],
        "saved_mean_std_tensors_checked": stat_count,
        "observed_forwards": observed,
        "matched_forward_tensors": all_matches,
        "expected_observed_tensors": 6 * observed,
        "requested_updates": ctx["end_step"] - ctx["start_step"],
        "original_anchor_count": len(used),
        "original_groups": sorted(used_groups),
        "forwards": results,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("video", "readback", "segment", "checkpoint", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in (
        "video-sha256",
        "readback-sha256",
        "context-sha256",
        "journal-sha256",
        "inventory-sha256",
    ):
        parser.add_argument("--" + name, required=True)
    args = vars(parser.parse_args(argv))
    out = args.pop("out")
    try:
        r = audit_forwards(**args)
        with out.open("xb") as f:
            f.write(canonical_json_line(r))
        print(
            f"{r['matched_forward_tensors']}/{r['expected_observed_tensors']} "
            "observed feature tensors matched"
        )
        return 0
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f"synthetic forward reconstruction refused: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
