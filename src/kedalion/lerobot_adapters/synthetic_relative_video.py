"""Encode pinned vector and synthetic raster editions into separate native video datasets."""

from __future__ import annotations

import argparse
import io
import os
import tempfile
from pathlib import Path

import numpy as np

from kedalion.bringup.stage_a_lineage import _document
from kedalion.bringup.synthetic_relative_readback import DATA_COLUMNS, _parquet_rows
from kedalion.bringup.training_view import _path, _publish, _read
from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads
from kedalion.lerobot_adapters.synthetic_relative_dataset import IDS, PARTS, VECTORS, _features

VIRTUAL = ("virtual_wide_minus", "virtual_wide_plus", "virtual_top")
CAPTION = "Maintain the initial relative gripperframe displacement in the generated model."


def _must(ok, msg):
    if not ok:
        raise ValueError(msg)


def _pinned(folder, name, pins):
    relative = Path(name)
    _must(
        not relative.is_absolute() and ".." not in relative.parts and relative.as_posix() == name,
        "invalid member name",
    )
    blob = _read(folder / relative)
    _must(sha256_hex(blob) == pins.get(name), f"member digest differs: {name}")
    return blob


def _new_video(root, repo_id, fps, features, codec):
    from lerobot.configs.video import RGBEncoderConfig
    from lerobot.datasets import LeRobotDataset

    return LeRobotDataset.create(
        repo_id,
        fps,
        features,
        root=root,
        robot_type="synthetic_so101_relative_model",
        use_videos=True,
        video_backend="pyav",
        rgb_encoder=RGBEncoderConfig(**codec),
        encoder_threads=1,
        streaming_encoding=False,
        image_writer_threads=0,
        image_writer_processes=0,
    )


def _rasters(folder, report):
    _must(
        report["view_order"] == list(VIRTUAL) and set(report["views"]) == set(VIRTUAL),
        "the three agreed virtual cameras are required",
    )
    _must(set(report["files"]) == {"frames.jsonl", "rgb.npy"}, "unexpected raster inventory")
    rows = [
        strict_json_loads(line)
        for line in _pinned(folder, "frames.jsonl", report["files"]).splitlines()
    ]
    rgb = np.load(io.BytesIO(_pinned(folder, "rgb.npy", report["files"])), allow_pickle=False)
    dims = report["views"][VIRTUAL[0]]["size_px"]
    _must(
        isinstance(dims, list)
        and len(dims) == 2
        and all(type(d) is int and d > 0 for d in dims)
        and all(report["views"][name]["size_px"] == dims for name in VIRTUAL),
        "virtual image dimensions differ",
    )
    _must(
        rows
        and len(rows) == report["source_anchors"]
        and report["image_count"] == 3 * len(rows)
        and rgb.dtype == np.uint8
        and rgb.shape == (len(rows), 3, dims[1], dims[0], 3),
        "RGB raster shape or image count differs",
    )
    for i, row in enumerate(rows):
        _must(
            type(row["raster_index"]) is int
            and row["raster_index"] == i
            and row["rgb_sha256"]
            == {name: sha256_hex(rgb[i, j].tobytes()) for j, name in enumerate(VIRTUAL)},
            "raster index or named RGB digest differs",
        )
    return rows, rgb


def _write_part(stage, part, edition, source, anchors, rgb, offset, codec):
    split = edition["partitions"][part]
    total = split["frames"]
    repo_id = f"local-fixture/{edition['session_id']}-virtual-{part.replace('_', '-')}"
    _must(len(anchors) >= offset + total, "missing original raster pointer")
    source_rows = []
    for name in sorted(
        k for k in split["files"] if k.startswith("data/") and k.endswith(".parquet")
    ):
        raw = _pinned(source / part, name, split["files"])
        source_rows.extend(_parquet_rows(raw, DATA_COLUMNS, frames=True))
    _must(len(source_rows) == total, "vector and raster row counts differ")
    fps = edition["export_fps"]
    features = _features() | {
        "observation.images." + name: {
            "dtype": "video",
            "shape": rgb.shape[2:],
            "names": ["height", "width", "channels"],
            "info": {"is_depth_map": False},
        }
        for name in VIRTUAL
    }
    ds = _new_video(stage / part, repo_id, fps, features, codec)
    index = 0
    for native, ep in enumerate(split["episodes"]):
        length = ep["source_endpoint_frame"]
        _must(
            ep["native_episode"] == native
            and ep["native_global_from"] == index
            and ep["native_global_to"] == index + length,
            "native episode interval differs",
        )
        for tick in range(length):
            original = source_rows[index]
            row = anchors[offset + index]
            ids = {
                "source_episode": ep["source_episode"],
                "source_frame": tick,
                "group": ep["group"],
                "direction": ep["direction"],
            }
            expected = ids | {"native_episode": native}
            _must(
                row["partition"] == part
                and all(type(row[k]) is int and row[k] == v for k, v in expected.items())
                and all(
                    type(original["simulation." + k]) is int and original["simulation." + k] == v
                    for k, v in ids.items()
                )
                and original["index"] == index
                and original["frame_index"] == tick
                and original["episode_index"] == native
                and original["task_index"] == 0
                and np.float32(tick / fps) == original["timestamp"],
                "native vector, split or original raster pointer differs",
            )
            vectors = {k: np.asarray(original[k], dtype=np.float32) for k in VECTORS}
            _must(
                all(a.shape == (12,) and np.isfinite(a).all() for a in vectors.values()),
                "invalid source vector",
            )
            ds.add_frame(
                vectors
                | {"simulation." + k: np.array([ids[k]], dtype=np.int64) for k in IDS}
                | {
                    "observation.images." + nm: rgb[offset + index, j]
                    for j, nm in enumerate(VIRTUAL)
                }
                | {"task": CAPTION}
            )
            index += 1
        ds.save_episode(parallel_encoding=False)
    _must(index == total, "unclaimed video frames")
    ds.finalize()
    root = stage / part
    return {
        "repo_id": repo_id,
        "episodes": split["episodes"],
        "frames": total,
        "files": {
            f.relative_to(root).as_posix(): sha256_hex(_read(f))
            for f in sorted(root.rglob("*"))
            if f.is_file()
        },
    }


def encode_edition(plan, plan_sha256, vector_edition, raster, out):
    spec = _document(plan, plan_sha256)
    _must(
        spec.get("schema_id") == "kedalion.synthetic-relative-video-plan.v1"
        and spec.get("scope") == "SIMULATION_ONLY",
        "invalid synthetic video plan",
    )
    codec = spec["codec"]
    _must(
        codec.get("vcodec") == "libsvtav1"
        and codec.get("pix_fmt") == "yuv420p"
        and set(codec) == {"vcodec", "pix_fmt", "g", "crf"}
        and type(codec["g"]) is int
        and codec["g"] > 0
        and type(codec["crf"]) is int,
        "expected explicit software AV1 plan",
    )
    edition = _document(vector_edition / "export.json", spec["vector_edition_sha256"])
    rec = _document(raster / "raster.json", spec["raster_receipt_sha256"])
    _must(
        edition.get("schema_id") == "kedalion.synthetic-relative-dataset.v1"
        and set(edition["partitions"]) == set(PARTS)
        and rec.get("schema_id") == "kedalion.synthetic-relative-rasters.v1"
        and rec.get("scope") == edition.get("scope") == spec["scope"]
        and rec["vector_edition_sha256"] == spec["vector_edition_sha256"],
        "vector edition and raster receipt do not join",
    )
    out = _path(out)
    if out.exists():
        raise FileExistsError(out)
    _must(
        out.parent.is_dir()
        and all(not out.is_relative_to(_path(src)) for src in (vector_edition, raster)),
        "choose a fresh output outside the two source editions",
    )
    rows, rgb = _rasters(raster, rec)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "edition"
        stage.mkdir()
        parts = {}
        offset = 0
        for part in PARTS:
            parts[part] = _write_part(
                stage, part, edition, vector_edition, rows, rgb, offset, codec
            )
            offset += parts[part]["frames"]
        _must(offset == len(rows), "unclaimed raster anchors")
        result = {
            "schema_id": "kedalion.synthetic-relative-video.v1",
            "scope": spec["scope"],
            "session_id": edition["session_id"],
            "export_fps": edition["export_fps"],
            "source_npz_sha256": edition["source_npz_sha256"],
            "vector_edition_sha256": spec["vector_edition_sha256"],
            "raster_receipt_sha256": spec["raster_receipt_sha256"],
            "plan_sha256": plan_sha256,
            "codec": codec,
            "view_order": list(VIRTUAL),
            "partitions": parts,
        }
        (stage / "video.json").write_bytes(canonical_json_line(result))
        _publish(stage, out)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "vector-edition", "raster", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    os.environ["HF_HUB_OFFLINE"] = "1"
    try:
        report = encode_edition(**vars(parser.parse_args(argv)))
        print("Encoded generated train and held-out datasets", report["view_order"])
        return 0
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f"synthetic video refused: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
