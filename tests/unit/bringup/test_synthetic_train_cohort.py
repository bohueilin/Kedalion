"""Synthetic ACT admission uses an entire original training split and an independent readback."""

import json

import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from tests.unit.bringup.test_synthetic_relative_dataset import NAMES, put

CAMS = ("virtual_wide_minus", "virtual_wide_plus", "virtual_top")


def sources(tmp_path):
    root = tmp_path / "video"
    root.mkdir()
    parts = {}
    reads = {}
    for part, group, original in (("train", 0, 0), ("held_out", 96, 192)):
        ep = []
        stamps = []
        for i, d in enumerate((-1, 1)):
            ep.append(
                {
                    "native_episode": i,
                    "source_episode": original + i,
                    "group": group,
                    "direction": d,
                    "native_global_from": 2 * i,
                    "native_global_to": 2 * i + 2,
                    "source_endpoint_frame": 2,
                }
            )
            for t in range(2):
                stamps.append(
                    {
                        "native_index": i * 2 + t,
                        "native_episode": i,
                        "source_episode": original + i,
                        "source_frame": t,
                        "group": group,
                        "direction": d,
                        "images": {c: {"rgb24_sha256": "1" * 64} for c in CAMS},
                    }
                )
        folder = root / part
        stats = {"action": {"count": [4]}, "observation.state": {"count": [4]}}
        files = {
            "meta/stats.json": canonical_json_line(stats),
            "meta/info.json": b"{}",
            "data/chunk-000/file-000.parquet": b"data" + part.encode(),
            "meta/episodes/chunk-000/file-000.parquet": b"meta",
            "meta/tasks.parquet": b"task",
        }
        files.update(
            {f"videos/observation.images.{nm}/chunk-000/file-000.mp4": nm.encode() for nm in CAMS}
        )
        for n, b in files.items():
            p = folder / n
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b)
        pins = {n: sha256_hex(v) for n, v in files.items()}
        parts[part] = {
            "repo_id": f"local-fixture/pilot-virtual-{part.replace('_', '-')}",
            "files": pins,
            "episodes": ep,
            "frames": 4,
        }
        reads[part] = {
            "native_frames": 4,
            "decoded_camera_frames": 12,
            "native_exact_camera_frames": 12,
            "vector_float32_values": 144,
            "native_stats_sha256": pins["meta/stats.json"],
            "frames": stamps,
            "streams": {nm: {"closest_raw_views": [nm]} for nm in CAMS},
        }
    v = put(
        root / "video.json",
        {
            "schema_id": "kedalion.synthetic-relative-video.v1",
            "scope": "SIMULATION_ONLY",
            "session_id": "pilot",
            "export_fps": 30,
            "view_order": list(CAMS),
            "source_npz_sha256": "c" * 64,
            "vector_edition_sha256": "a" * 64,
            "raster_receipt_sha256": "b" * 64,
            "partitions": parts,
        },
    )
    report = tmp_path / "readback.json"
    rp = put(
        report,
        {
            "schema_id": "kedalion.synthetic-relative-video-readback.v1",
            "scope": "SIMULATION_ONLY",
            "video_sha256": v,
            "vector_edition_sha256": "a" * 64,
            "raster_receipt_sha256": "b" * 64,
            "partitions": reads,
        },
    )
    return dict(video=root, video_sha256=v, readback=report, readback_sha256=rp), parts, reads


def test_whole_original_train_partition_without_hardware_ledger(tmp_path):
    from kedalion.bringup.synthetic_train_cohort import select_cohort

    kw, parts, _ = sources(tmp_path)
    s = select_cohort(**kw)
    assert (
        s["schema_id"] == "kedalion.synthetic-training-cohort.v1"
        and s["scope"] == "SIMULATION_ONLY"
    )
    assert s["selected_episode_ids"] == [0, 1]
    assert s["source_files"] == parts["train"]["files"]
    assert s["stats_sha256"] == parts["train"]["files"]["meta/stats.json"]
    assert s["training"]["source_episodes"] == [0, 1] and s["held_out"]["source_episodes"] == [
        192,
        193,
    ]
    assert s["training"]["original_groups"] == [0] and s["held_out"]["original_groups"] == [96]
    assert s["training"]["frames"] == 4 and s["held_out"]["frames"] == 4
    assert s["training"]["repo_id"] != s["held_out"]["repo_id"]
    assert s["motion_order"] == NAMES
    assert "ledger" not in s and "verdict" not in s


@pytest.mark.parametrize(
    "change",
    [
        "scope",
        "wrong_split",
        "source_order",
        "one_twin",
        "frame_coverage",
        "observation",
        "source_pin",
        "actual_source",
        "unexpected_member",
        "stats",
        "duplicate_group",
        "duplicate_episode",
    ],
)
def test_synthetic_cohort_refuses_incomplete_or_crossed_sources(tmp_path, change):
    from kedalion.bringup.synthetic_train_cohort import select_cohort

    kw, _, _ = sources(tmp_path)
    ed = json.loads((kw["video"] / "video.json").read_bytes())
    rb = json.loads(kw["readback"].read_bytes())
    val = rb["partitions"]["held_out"]
    train = ed["partitions"]["train"]
    if change == "scope":
        ed["scope"] = "MEASURED"
    if change == "wrong_split":
        rb["partitions"]["train"], rb["partitions"]["held_out"] = val, rb["partitions"]["train"]
    if change == "source_order":
        val["frames"].reverse()
    if change == "one_twin":
        train["episodes"][1]["direction"] = -1
    if change == "frame_coverage":
        val["native_exact_camera_frames"] -= 1
    if change == "observation":
        del val["frames"][0]["images"][CAMS[0]]
    if change == "source_pin":
        rb["raster_receipt_sha256"] = "e" * 64
    if change == "actual_source":
        (kw["video"] / "train/data/chunk-000/file-000.parquet").write_text("replaced")
    if change == "unexpected_member":
        (kw["video"] / "train/data/other.parquet").write_text("new shard")
    if change == "stats":
        train["files"]["meta/stats.json"] = "f" * 64
    if change == "duplicate_group":
        for x in ed["partitions"]["held_out"]["episodes"] + val["frames"]:
            x["group"] = 0
    if change == "duplicate_episode":
        for x in ed["partitions"]["held_out"]["episodes"] + val["frames"]:
            x["source_episode"] -= 192
    kw["video_sha256"] = put(kw["video"] / "video.json", ed)
    rb["video_sha256"] = kw["video_sha256"]
    kw["readback_sha256"] = put(kw["readback"], rb)
    with pytest.raises(ValueError):
        select_cohort(**kw)
