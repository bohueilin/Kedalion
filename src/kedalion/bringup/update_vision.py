"""Reconstruct generated CPU ACT image inputs from the three pinned recording files."""

from __future__ import annotations

import argparse
import io
import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

from kedalion.bringup.stage_a_lineage import _document
from kedalion.bringup.training_view import SCHEMA as VIEW_SCHEMA
from kedalion.bringup.training_view import VIDEO_PATH, _path, _read
from kedalion.bringup.update_journal import (
    IDS,
    _digest,
    _natural,
    _require,
    audit_journal,
    validate_context,
)
from kedalion.bringup.update_normalization import CONFIG, F32, _processor
from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex, strict_json_loads

CAMERAS = tuple("observation.images." + key for key in ("overhead", "wrist_left", "wrist_right"))
TRAIN_CONFIG = "pretrained_model/train_config.json"
# LeRobot 0.6.1 lerobot.utils.constants.IMAGENET_STATS, applied by datasets.factory.
MEAN = np.array([0.485, 0.456, 0.406], dtype=F32)[:, None, None]
STD = np.array([0.229, 0.224, 0.225], dtype=F32)[:, None, None]


def _table_rows(blob, columns):
    try:
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise ValueError("use the locked dataset environment to decode original Parquet") from exc
    table = pq.ParquetFile(io.BytesIO(blob))
    _require(set(columns).issubset(table.schema_arrow.names), "missing required Parquet columns")
    return [
        r for b in table.iter_batches(columns=columns, use_threads=False) for r in b.to_pylist()
    ]


def _decode_media(blob):
    try:
        import av
    except ImportError as exc:
        raise ValueError(
            "use the locked PyAV dataset environment to decode generated videos"
        ) from exc
    with av.open(io.BytesIO(blob), mode="r") as container:
        _require(len(container.streams.video) == 1, "expected a single recorded video stream")
        stream = container.streams.video[0]
        _require(stream.time_base is not None, "recorded stream lacks presentation time base")
        time_base = Fraction(stream.time_base)
        frames = [
            (f.pts, time_base, f.to_ndarray(format="rgb24")) for f in container.decode(stream)
        ]
        return {
            "decoder": {
                "pyav": av.__version__,
                "codec": stream.codec_context.name,
                "library_versions": {k: list(v) for k, v in sorted(av.library_versions.items())},
            },
            "frames": frames,
        }


def _file(root, name, pins):
    _require(_digest(pins.get(name)), f"missing source pin: {name}")
    raw = _read(root / name)
    _require(sha256_hex(raw) == pins[name], f"source pin differs: {name}")
    return raw


def _one_shard(pins, prefix):
    names = [k for k in pins if k.startswith(prefix) and k.endswith(".parquet")]
    _require(len(names) == 1, f"requires one complete {prefix} Parquet shard")
    return names[0]


def _finite(value):
    return type(value) in (float, int) and abs(value) <= sys.float_info.max


def _settings(train, proc, members, info):
    data, policy = train.get("dataset"), train.get("policy")
    _require(
        isinstance(data, dict)
        and isinstance(policy, dict)
        and policy.get("type") == "act"
        and type(policy.get("n_obs_steps")) is int
        and policy["n_obs_steps"] == 1
        and data.get("video_backend") == "pyav"
        and data.get("return_uint8") is False
        and data.get("use_imagenet_stats") is True
        and data.get("streaming") is False
        and isinstance(data.get("image_transforms"), dict)
        and data["image_transforms"].get("enable") is False
        and train.get("rename_map") == {},
        "unsupported observation window, video backend, visual transforms or normalization preset",
    )
    tol = train.get("tolerance_s")
    _require(_finite(tol) and 0 < tol <= float(np.finfo(F32).max), "invalid frame tolerance")
    tolerance = np.float32(tol)
    _require(tolerance > 0, "frame tolerance underflows float32")
    eps, state = _processor(proc, members)
    norm = proc["steps"][-1]["config"]
    _require(norm["norm_map"].get("VISUAL") == "MEAN_STD", "unsupported visual normalization mode")
    keys = norm.get("normalize_observation_keys")
    _require(keys is None or set(CAMERAS).issubset(keys), "normalizer excludes a camera")
    _require(
        isinstance(info, dict) and info.get("video_path") == VIDEO_PATH,
        "unsupported LeRobot video path schema",
    )
    features = info.get("features")
    _require(
        isinstance(features, dict) and isinstance(policy.get("input_features"), dict),
        "missing camera features",
    )
    dataset_cameras = {
        k for k, f in features.items() if isinstance(f, dict) and f.get("dtype") == "video"
    }
    _require(dataset_cameras == set(CAMERAS), "three original recording cameras required")
    shapes = {}
    for cam in CAMERAS:
        entry = features[cam]
        h = entry.get("shape")
        _require(
            isinstance(h, list)
            and len(h) == 3
            and all(_natural(v) and v > 0 for v in h)
            and h[2] == 3
            and isinstance(entry.get("info"), dict)
            and entry["info"].get("is_depth_map") is False,
            "expected an RGB recording",
        )
        shape = [3, h[0], h[1]]
        feature = {"type": "VISUAL", "shape": shape}
        _require(
            all(
                canonical_json_bytes(f.get(cam)) == canonical_json_bytes(feature)
                for f in (norm["features"], policy["input_features"])
            ),
            "camera feature shape mismatch",
        )
        shapes[cam] = shape
    return tolerance, eps, shapes, state


def _timestamps(media):
    times = []
    previous = None
    for pts, base, _ in media["frames"]:
        if type(pts) is not int or base <= 0:
            return None
        exact = pts * base
        if previous is not None and exact <= previous:
            return None
        previous = exact
        times.append(float(exact))
    return np.asarray(times, dtype=F32) if times else None


def _closest(times, target, tolerance):
    if times is None:
        return None, "missing or non-increasing presentation timestamps"
    distance = np.abs(times - np.float32(target))
    minimum = np.min(distance)
    where = np.flatnonzero(distance == minimum)
    if len(where) != 1:
        return None, "multiple closest presentation frames"
    if not minimum < tolerance:
        return None, "closest frame outside the configured tolerance"
    return int(where[0]), None


class _Archive:
    def __init__(self, root, pins, episodes, samples, tolerance, eps, shapes):
        self.root, self.pins = root, pins
        self.episodes, self.samples = episodes, samples
        self.tolerance, self.eps, self.shapes = tolerance, eps, shapes
        self.cache = {}

    def media(self, name):
        _require(_digest(self.pins.get(name)), f"missing media digest: {name}")
        if name not in self.cache:
            path = _path(self.root / name)
            value = None
            if path.exists():
                media = _decode_media(_file(self.root, name, self.pins))
                value = (media, _timestamps(media))
            self.cache[name] = value
        return self.cache[name]

    def camera(self, cam, anchors, receipt):
        shape = [len(anchors), *self.shapes[cam]]
        _require(
            isinstance(receipt, dict)
            and receipt.get("dtype") == "torch.float32"
            and receipt.get("shape") == shape
            and _digest(receipt.get("sha256")),
            f"missing or invalid forward image tensor: {cam}",
        )
        info, rgb_frames = [], []
        for anchor in anchors:
            ep = self.episodes.get(anchor["episode_index"])
            _require(
                ep is not None
                and all(
                    _natural(ep.get(k))
                    for k in ("dataset_from_index", "dataset_to_index", "length")
                )
                and ep["dataset_to_index"] - ep["dataset_from_index"] == ep["length"]
                and anchor["index"] == ep["dataset_from_index"] + anchor["frame_index"]
                and anchor["index"] < ep["dataset_to_index"],
                "original episode video interval disagrees",
            )
            prefix = "videos/" + cam + "/"
            chunk, file = ep[prefix + "chunk_index"], ep[prefix + "file_index"]
            start, end = ep[prefix + "from_timestamp"], ep[prefix + "to_timestamp"]
            at = self.samples[anchor["index"]]["timestamp"]
            _require(
                _natural(chunk)
                and _natural(file)
                and _finite(start)
                and _finite(end)
                and _finite(at)
                and 0 <= start < end
                and 0 <= at
                and start <= start + at < end,
                f"invalid original camera offset or timestamp: {cam}",
            )
            target = start + at
            name = VIDEO_PATH.format(video_key=cam, chunk_index=chunk, file_index=file)
            entry = {
                "index": anchor["index"],
                "episode_index": anchor["episode_index"],
                "frame_index": anchor["frame_index"],
                "episode_offset_s": start,
                "requested_time_s": target,
                "media": name,
                "media_sha256": self.pins.get(name),
            }
            src = self.media(name)
            if src is None:
                return {
                    "status": "MEDIA_UNAVAILABLE",
                    "frames": [*info, entry],
                    "observed_sha256": receipt["sha256"],
                }
            media, times = src
            slot, why = _closest(times, target, self.tolerance)
            if slot is not None and not np.float32(start) <= times[slot] < np.float32(end):
                why = "closest presentation frame lies outside the recorded episode interval"
            if why is not None:
                return {
                    "status": "TIMESTAMP_UNRESOLVED",
                    "reason": why,
                    "frames": [*info, entry],
                    "observed_sha256": receipt["sha256"],
                }
            pts, base, pixels = media["frames"][slot]
            _require(
                pixels.dtype == np.uint8 and list(pixels.shape) == [shape[2], shape[3], 3],
                "decoded RGB24 shape disagrees with camera",
            )
            info.append(
                entry
                | {
                    "pts": pts,
                    "time_base": [base.numerator, base.denominator],
                    "rgb24_sha256": sha256_hex(pixels.tobytes(order="C")),
                }
            )
            rgb_frames.append(pixels.transpose(2, 0, 1))
        rgb = np.stack(rgb_frames)
        values = np.divide(rgb.astype(F32), np.float32(255), dtype=F32)
        prepared = np.divide(
            np.subtract(values, MEAN, dtype=F32), np.add(STD, self.eps, dtype=F32), dtype=F32
        )
        reconstructed = sha256_hex(prepared.tobytes(order="C"))
        return {
            "status": "MATCHED" if reconstructed == receipt["sha256"] else "DIFFERS",
            "reconstructed_sha256": reconstructed,
            "observed_sha256": receipt["sha256"],
            "rgb_chw_batch_sha256": sha256_hex(rgb.tobytes(order="C")),
            "shape": shape,
            "frames": info,
        }


def audit_vision(
    segment_dir,
    context_sha256,
    journal_sha256,
    inventory_sha256,
    checkpoint_step,
    dataset_root,
    train_config,
    processor_config,
):
    ctx = _document(segment_dir / "expected-context.json", context_sha256)
    validate_context(ctx)
    _require(
        _natural(checkpoint_step) and ctx["start_step"] < checkpoint_step <= ctx["end_step"],
        "invalid checkpoint step",
    )
    inventory = _document(segment_dir / "checkpoints.json", inventory_sha256)
    names = [k for k in inventory if k.isascii() and k.isdigit() and int(k) == checkpoint_step]
    _require(
        len(names) == 1 and isinstance(inventory[names[0]], dict),
        "missing or ambiguous numeric checkpoint",
    )
    members = inventory[names[0]]
    train = _document(train_config, members.get(TRAIN_CONFIG))
    proc = _document(processor_config, members.get(CONFIG))
    view = _document(segment_dir / "selected-view.json", ctx["selected_view_sha256"])
    pins = view.get("source_files")
    _require(
        view.get("schema_id") == VIEW_SCHEMA
        and isinstance(pins, dict)
        and canonical_json_bytes(view.get("selected_episode_ids"))
        == canonical_json_bytes(ctx["selected_episodes"]),
        "selected view disagrees with process",
    )
    info = strict_json_loads(_file(dataset_root, "meta/info.json", pins))
    tolerance, eps, shapes, state = _settings(train, proc, members, info)
    frame_shard = _one_shard(pins, "data/")
    _require(pins[frame_shard] == ctx["original_parquet_sha256"], "original Parquet pin differs")
    frame_rows = _table_rows(
        _file(dataset_root, frame_shard, pins), [*IDS, "timestamp", "action", "observation.state"]
    )
    meta = _one_shard(pins, "meta/episodes/")
    fields = ["episode_index", "dataset_from_index", "dataset_to_index", "length"]
    fields.extend(
        f"videos/{cam}/{key}"
        for cam in CAMERAS
        for key in ("chunk_index", "file_index", "from_timestamp", "to_timestamp")
    )
    ep_rows = _table_rows(_file(dataset_root, meta, pins), fields)
    episodes = {}
    for row in ep_rows:
        i = row.get("episode_index")
        _require(
            _natural(i) and i not in episodes and set(fields).issubset(row),
            "incomplete or duplicate episode video metadata",
        )
        episodes[i] = row
    journal_file = segment_dir / "journal.jsonl"
    journal = audit_journal(journal_file, ctx, frame_rows)
    _require(journal["journal_sha256"] == journal_sha256, "journal pin differs")
    updates = {r["step"]: r for r in journal["updates"]}
    _require(
        max(updates, default=ctx["start_step"]) <= checkpoint_step,
        "journal extends beyond numeric checkpoint",
    )
    raw = _read(journal_file)
    _require(sha256_hex(raw) == journal_sha256, "journal changed during pixel replay")
    archive = _Archive(
        dataset_root, pins, episodes, {r["index"]: r for r in frame_rows}, tolerance, eps, shapes
    )
    forwards = []
    compared = matched = scalars = 0
    for line in raw.split(b"\n")[:-1]:
        row = strict_json_loads(line)
        if row["kind"] != "update" or "forward_enter" not in row["witness"]["events"]:
            continue
        u = updates[row["step"]]
        tensors = row["witness"]["forward_tensors"]
        cameras = {cam: archive.camera(cam, u["rows"], tensors.get(cam)) for cam in CAMERAS}
        equivalent = {}
        for cam, value in cameras.items():
            if value["status"] in ("MATCHED", "DIFFERS"):
                compared += 1
                matched += int(value["status"] == "MATCHED")
                scalars += math.prod(value["shape"])
                equivalent.setdefault(
                    (tuple(value["shape"]), value["rgb_chw_batch_sha256"]), []
                ).append(cam)
        forwards.append(
            {
                "step": row["step"],
                "update_status": u["status"],
                "cameras": cameras,
                "pixel_equivalent_camera_groups": [
                    group for group in equivalent.values() if len(group) > 1
                ],
            }
        )
    expected = len(forwards) * len(CAMERAS)
    if not expected:
        status = "NO_OBSERVED_FORWARD"
    elif matched < compared:
        status = "VISION_DIFFERS"
    elif compared < expected:
        status = "INCOMPLETE_MEDIA"
    else:
        status = "MATCHED_OBSERVED_FORWARD"
    return {
        "schema_id": "kedalion.optimizer-vision-report.v1",
        "scope": ctx["scope"],
        "process_id": ctx["process_id"],
        "attempt_sha256": ctx["attempt_sha256"],
        "journal_status": journal["status"],
        "journal_sha256": journal_sha256,
        "context_sha256": context_sha256,
        "checkpoint_step": checkpoint_step,
        "inventory_sha256": inventory_sha256,
        "selected_view_sha256": ctx["selected_view_sha256"],
        "original_parquet_sha256": ctx["original_parquet_sha256"],
        "episode_metadata_sha256": pins[meta],
        "info_sha256": pins["meta/info.json"],
        "train_config_sha256": members[TRAIN_CONFIG],
        "processor_config_sha256": members[CONFIG],
        "saved_normalizer_state": state,
        "visual_preset": "LeRobot 0.6.1 IMAGENET_STATS",
        "decoder_by_media": {
            k: v[0]["decoder"] if v is not None else None for k, v in sorted(archive.cache.items())
        },
        "vision_status": status,
        "compared_forwards": len(forwards),
        "expected_camera_forwards": expected,
        "compared_camera_forwards": compared,
        "matched_camera_forwards": matched,
        "camera_pixel_scalars_compared": scalars,
        "forwards": forwards,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("segment-dir", "dataset-root", "train-config", "processor-config"):
        parser.add_argument("--" + flag, type=Path, required=True)
    for flag in ("context-sha256", "journal-sha256", "inventory-sha256"):
        parser.add_argument("--" + flag, required=True)
    parser.add_argument("--checkpoint-step", type=int, required=True)
    try:
        report = audit_vision(**vars(parser.parse_args(argv)))
        print(canonical_json_bytes(report).decode())
        return (
            0
            if report["vision_status"] == "MATCHED_OBSERVED_FORWARD"
            and report["journal_status"] == "COMPLETE"
            else 2
        )
    except (ValueError, OSError) as exc:
        print(f"pixel reconstruction refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
