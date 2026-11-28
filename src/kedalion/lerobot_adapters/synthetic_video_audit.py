"""Read generated camera streams through PyAV and the native dataset at each original anchor."""

from __future__ import annotations

import argparse
import io
import math
import os
from fractions import Fraction
from pathlib import Path

import numpy as np

from kedalion.bringup.stage_a_lineage import _document
from kedalion.bringup.synthetic_relative_readback import (
    DATA_COLUMNS,
    SOURCE_IDS,
    VECTORS,
    _parquet_rows,
)
from kedalion.bringup.training_view import VIDEO_PATH
from kedalion.bringup.update_vision import _decode_media, _file, _one_shard, _table_rows
from kedalion.evidence.canonical import (
    canonical_json_bytes,
    canonical_json_line,
    sha256_hex,
    strict_json_loads,
)

VIEWS = ("virtual_wide_minus", "virtual_wide_plus", "virtual_top")
CAMERA_KEYS = tuple("observation.images." + nm for nm in VIEWS)
EP_COLUMNS = ["episode_index", "length", "dataset_from_index", "dataset_to_index"] + [
    f"videos/{key}/{item}"
    for key in CAMERA_KEYS
    for item in ("chunk_index", "file_index", "from_timestamp", "to_timestamp")
]


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _vectors_match(a, b):
    for k in VECTORS:
        left, right = (np.asarray(row[k], dtype="<f4") for row in (a, b))
        _check(
            left.shape == right.shape == (12,)
            and np.isfinite(left).all()
            and left.tobytes() == right.tobytes(),
            f"new Parquet differs from original vector column {k}",
        )
    for k in set(DATA_COLUMNS) - set(VECTORS) - {"timestamp"}:
        _check(
            type(a[k]) is int and type(b[k]) is int and a[k] == b[k],
            f"original row field {k} differs",
        )
    _check(
        np.float32(a["timestamp"]).tobytes() == np.float32(b["timestamp"]).tobytes(),
        "original frame time differs",
    )


def _frame_offset(value, fps):
    _check(
        type(value) in (float, int) and math.isfinite(value) and value >= 0,
        "invalid native clip endpoint",
    )
    tick = round(value * fps)
    # Native metadata accumulates whole episode durations as binary64 seconds.
    _check(abs(value - tick / fps) <= 4 * math.ulp(value), "fractional-frame native clip endpoint")
    return tick


def audit_partition(
    *, part, fps, vector_rows, video_rows, episodes, raw_rgb, anchors, streams, native_item
):
    n = len(anchors)
    _check(
        type(fps) is int
        and fps > 0
        and n == len(vector_rows) == len(video_rows) == len(raw_rgb)
        and n > 0,
        "raw raster and both Parquet frame counts must agree",
    )
    _check(
        raw_rgb.ndim == 5
        and raw_rgb.dtype == np.uint8
        and raw_rgb.shape[1] == 3
        and raw_rgb.shape[-1] == 3,
        "invalid raw RGB array",
    )
    sums = np.zeros((3, 3), np.int64)
    peaks = np.zeros(3, np.int64)
    used = {file: set() for file in streams}
    records = []
    for native, ep in enumerate(episodes):
        begin, end = ep["dataset_from_index"], ep["dataset_to_index"]
        _check(
            type(ep["episode_index"]) is int
            and ep["episode_index"] == native
            and begin == len(records)
            and begin < end <= n
            and end - begin == ep["length"],
            "invalid or overlapping native episode interval",
        )
        cams = []
        for key in CAMERA_KEYS:
            prefix = f"videos/{key}/"
            chunk, file = (ep[prefix + s] for s in ("chunk_index", "file_index"))
            _check(all(type(k) is int and k >= 0 for k in (chunk, file)), "invalid media shard")
            path = VIDEO_PATH.format(video_key=key, chunk_index=chunk, file_index=file)
            first, last = (
                _frame_offset(ep[prefix + s], fps) for s in ("from_timestamp", "to_timestamp")
            )
            _check(
                path in streams and len(streams[path]) >= last and last - first == end - begin,
                "missing MP4 or inconsistent episode video extent",
            )
            cams.append((path, first))
        for i in range(begin, end):
            local = i - begin
            a, b, anchor = vector_rows[i], video_rows[i], anchors[i]
            _vectors_match(a, b)
            _check(
                a["index"] == i
                and a["episode_index"] == native
                and a["frame_index"] == local
                and np.float32(a["timestamp"]) == np.float32(local / fps)
                and anchor["partition"] == part
                and anchor["native_episode"] == native
                and anchor["source_frame"] == local
                and all(
                    type(anchor[k]) is int and a["simulation." + k] == anchor[k] for k in SOURCE_IDS
                ),
                "source identity, native row order or clock differs",
            )
            for j, nm in enumerate(VIEWS):
                _check(
                    anchor["rgb_sha256"][nm] == sha256_hex(raw_rgb[i, j].tobytes()),
                    "raw raster digest differs",
                )
            observed = native_item(i)
            entry = {
                "native_index": i,
                "native_episode": native,
                "raster_index": anchor["raster_index"],
                **{k: anchor[k] for k in SOURCE_IDS},
                "images": {},
            }
            for j, (nm, (file, first)) in enumerate(zip(VIEWS, cams, strict=True)):
                slot = first + local
                pts, base, pixels = streams[file][slot]
                _check(
                    type(pts) is int
                    and base > 0
                    and pts * base == Fraction(slot, fps)
                    and slot not in used[file],
                    "invalid, duplicate or off-grid MP4 presentation time",
                )
                used[file].add(slot)
                _check(
                    pixels.dtype == np.uint8 and pixels.shape == raw_rgb[i, j].shape,
                    "invalid decoded RGB24 pixels",
                )
                tensor = np.asarray(observed[CAMERA_KEYS[j]])
                _check(
                    tensor.dtype == np.uint8 and np.array_equal(tensor, pixels.transpose(2, 0, 1)),
                    f"native camera reader disagrees with PyAV at {part}/{i}/{nm}",
                )
                diff = np.abs(raw_rgb[i].astype(np.int16) - pixels.astype(np.int16))
                sums[j] += diff.sum(axis=(1, 2, 3), dtype=np.int64)
                peaks[j] = max(peaks[j], diff[j].max())
                entry["images"][nm] = {
                    "file": file,
                    "pts": pts,
                    "time_base": [base.numerator, base.denominator],
                    "rgb24_sha256": sha256_hex(pixels.tobytes()),
                    "raw_rgb_sha256": anchor["rgb_sha256"][nm],
                }
            records.append(entry)
    _check(
        len(records) == n
        and all(slots and len(slots) == len(streams[file]) for file, slots in used.items()),
        "unused source rows or undeclared/unconsumed media frames",
    )
    metric = {}
    channels = int(np.prod(raw_rgb.shape[2:])) * n
    for j, nm in enumerate(VIEWS):
        metric[nm] = {
            "max_abs_channel_error": int(peaks[j]),
            "mean_abs_channel_error": float(sums[j, j] / channels),
            "absolute_error_by_raw_view": dict(zip(VIEWS, sums[j].tolist(), strict=True)),
            "closest_raw_views": [v for c, v in enumerate(VIEWS) if sums[j, c] == np.min(sums[j])],
        }
    return {
        "native_frames": n,
        "decoded_camera_frames": 3 * n,
        "native_exact_camera_frames": 3 * n,
        "vector_float32_values": 36 * n,
        "streams": metric,
        "frames": records,
    }


def audit_video(video, video_sha256, vector, raster):
    from lerobot.datasets import LeRobotDataset

    rec = _document(video / "video.json", video_sha256)
    _check(
        rec.get("schema_id") == "kedalion.synthetic-relative-video.v1"
        and rec.get("scope") == "SIMULATION_ONLY"
        and rec.get("view_order") == list(VIEWS),
        "wrong synthetic video receipt",
    )
    original = _document(vector / "export.json", rec["vector_edition_sha256"])
    raw = _document(raster / "raster.json", rec["raster_receipt_sha256"])
    _check(
        original.get("schema_id") == "kedalion.synthetic-relative-dataset.v1"
        and raw.get("schema_id") == "kedalion.synthetic-relative-rasters.v1"
        and raw.get("vector_edition_sha256") == rec["vector_edition_sha256"]
        and raw.get("view_order") == list(VIEWS)
        and rec["session_id"] == original["session_id"]
        and original.get("scope") == raw.get("scope") == rec["scope"],
        "parent raster/vector edition disagrees",
    )
    rows = [
        strict_json_loads(line) for line in _file(raster, "frames.jsonl", raw["files"]).splitlines()
    ]
    rgb = np.load(io.BytesIO(_file(raster, "rgb.npy", raw["files"])), allow_pickle=False)
    _check(
        len(rows) == len(rgb) == raw["source_anchors"]
        and [r["raster_index"] for r in rows] == list(range(len(rows))),
        "raw raster index count or order disagrees",
    )
    parts = {}
    offset = 0
    for part in ("train", "held_out"):
        r = rec["partitions"][part]
        v = original["partitions"][part]
        _check(
            r["episodes"] == v["episodes"] and r["frames"] == v["frames"],
            "source partition membership changed",
        )
        src, root = vector / part, video / part
        # This diagnostic requires the bounded edition's single data and episode shard.
        for name in r["files"]:
            _file(root, name, r["files"])
        old = _parquet_rows(
            _file(src, _one_shard(v["files"], "data/"), v["files"]), DATA_COLUMNS, frames=True
        )
        now = _parquet_rows(
            _file(root, _one_shard(r["files"], "data/"), r["files"]), DATA_COLUMNS, frames=True
        )
        ep = _table_rows(
            _file(root, _one_shard(r["files"], "meta/episodes/"), r["files"]), EP_COLUMNS
        )
        info = strict_json_loads(_file(root, "meta/info.json", r["files"]))
        _check(
            info["fps"] == rec["export_fps"] == original["export_fps"]
            and info["total_frames"] == r["frames"]
            and info["total_episodes"] == len(ep)
            and set(k for k, w in info["features"].items() if w["dtype"] == "video")
            == set(CAMERA_KEYS),
            "native metadata and fresh split count disagree",
        )
        native = LeRobotDataset(r["repo_id"], root=root, video_backend="pyav", return_uint8=True)
        _check(
            len(native) == len(now) and native.num_episodes == len(ep),
            "native RGB dataset length differs",
        )
        media = {
            name: _decode_media(_file(root, name, r["files"]))
            for name in r["files"]
            if name.endswith(".mp4")
        }
        stop = offset + r["frames"]
        parts[part] = audit_partition(
            part=part,
            fps=info["fps"],
            vector_rows=old,
            video_rows=now,
            episodes=ep,
            raw_rgb=rgb[offset:stop],
            anchors=rows[offset:stop],
            streams={k: m["frames"] for k, m in media.items()},
            native_item=native.__getitem__,
        )
        parts[part]["decoders"] = {k: m["decoder"] for k, m in media.items()}
        parts[part]["native_stats_sha256"] = r["files"]["meta/stats.json"]
        offset = stop
    _check(offset == len(rows), "unused raster rows")
    return {
        "scope": "SIMULATION_ONLY",
        "schema_id": "kedalion.synthetic-relative-video-readback.v1",
        "video_sha256": video_sha256,
        "vector_edition_sha256": rec["vector_edition_sha256"],
        "raster_receipt_sha256": rec["raster_receipt_sha256"],
        "partitions": parts,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("video", "vector", "raster", "out"):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("--video-sha256", required=True)
    args = vars(parser.parse_args(argv))
    out = args.pop("out")
    os.environ["HF_HUB_OFFLINE"] = "1"
    try:
        result = audit_video(**args)
        with out.open("xb") as file:
            file.write(canonical_json_line(result))
        print(
            canonical_json_bytes(
                {s: m["native_exact_camera_frames"] for s, m in result["partitions"].items()}
            ).decode()
        )
        return 0
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f"generated camera readback refused: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
