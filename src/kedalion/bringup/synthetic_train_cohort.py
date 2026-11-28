"""Bind a generated training split and its held-out sibling to an independent video readback."""

from __future__ import annotations

import argparse
from pathlib import Path

from kedalion.bringup.stage_a_lineage import _document
from kedalion.bringup.training_view import _inventory
from kedalion.bringup.update_journal import _digest, _natural
from kedalion.evidence.canonical import canonical_json_line
from kedalion.evidence.sidecar_bus import MOTOR_NAMES

SCHEMA = "kedalion.synthetic-training-cohort.v1"
CAMERAS = ("virtual_wide_minus", "virtual_wide_plus", "virtual_top")


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _split(part, video, edition, readback):
    native = edition["partitions"][part]
    checked = readback["partitions"][part]
    pins = native["files"]
    _require(_inventory(video / part) == pins, "native split file inventory differs")
    n = native["frames"]
    episodes = native["episodes"]
    rows = checked["frames"]
    _require(
        _natural(n)
        and n > 0
        and checked["native_frames"] == n == len(rows)
        and checked["decoded_camera_frames"] == checked["native_exact_camera_frames"] == 3 * n
        and checked["vector_float32_values"] == 36 * n
        and checked["native_stats_sha256"] == pins["meta/stats.json"],
        "incomplete independently decoded original observations, vectors or statistics",
    )
    _require(
        native["repo_id"]
        == f"local-fixture/{edition['session_id']}-virtual-{part.replace('_', '-')}",
        "wrong synthetic repository split",
    )
    groups = {}
    originals = []
    offset = 0
    for i, episode in enumerate(episodes):
        ep, group, direction = (episode[k] for k in ("source_episode", "group", "direction"))
        length = episode["source_endpoint_frame"]
        _require(
            _natural(ep)
            and ep not in originals
            and _natural(group)
            and type(direction) is int
            and direction in (-1, 1)
            and episode["native_episode"] == i
            and _natural(length)
            and length > 0
            and episode["native_global_from"] == offset
            and episode["native_global_to"] == offset + length <= n,
            "invalid or repeated native/original episode binding",
        )
        originals.append(ep)
        groups.setdefault(group, []).append(direction)
        for t in range(length):
            row = rows[offset + t]
            expected = {
                "native_index": offset + t,
                "native_episode": i,
                "source_episode": ep,
                "source_frame": t,
                "group": group,
                "direction": direction,
            }
            _require(
                all(type(row[k]) is int and row[k] == v for k, v in expected.items()),
                "original frame/split join differs",
            )
            frames = row["images"]
            _require(
                frames.keys() == set(CAMERAS)
                and all(_digest(im.get("rgb24_sha256")) for im in frames.values()),
                "missing original named observation",
            )
        offset += length
    _require(
        offset == n and all(sorted(v) == [-1, 1] for v in groups.values()),
        "expected two signed twins per original group",
    )
    return {
        "repo_id": native["repo_id"],
        "original_groups": sorted(groups),
        "source_episodes": originals,
        "native_episodes": list(range(len(episodes))),
        "frames": n,
    }


def select_cohort(video, video_sha256, readback, readback_sha256):
    edition = _document(video / "video.json", video_sha256)
    rb = _document(readback, readback_sha256)
    _require(
        edition.get("schema_id") == "kedalion.synthetic-relative-video.v1"
        and rb.get("schema_id") == "kedalion.synthetic-relative-video-readback.v1"
        and rb.get("scope") == edition.get("scope") == "SIMULATION_ONLY"
        and rb.get("video_sha256") == video_sha256
        and edition.get("view_order") == list(CAMERAS)
        and rb["partitions"].keys() == edition["partitions"].keys() == {"train", "held_out"}
        and all(
            _digest(edition.get(k)) and rb.get(k) == edition[k]
            for k in ("vector_edition_sha256", "raster_receipt_sha256")
        )
        and _digest(edition.get("source_npz_sha256")),
        "wrong generated study, parent sources or scope",
    )
    training = _split("train", video, edition, rb)
    held_out = _split("held_out", video, edition, rb)
    for k in ("source_episodes", "original_groups"):
        _require(
            not set(training[k]) & set(held_out[k]),
            "original train and held-out memberships overlap",
        )
    pins = edition["partitions"]["train"]["files"]
    return {
        "schema_id": SCHEMA,
        "scope": "SIMULATION_ONLY",
        "session_id": edition["session_id"],
        "video_sha256": video_sha256,
        "readback_sha256": readback_sha256,
        "vector_edition_sha256": edition["vector_edition_sha256"],
        "raster_receipt_sha256": edition["raster_receipt_sha256"],
        "source_npz_sha256": edition["source_npz_sha256"],
        "training": training,
        "held_out": held_out,
        "selected_episode_ids": training["native_episodes"],
        "source_files": pins,
        "stats_sha256": pins["meta/stats.json"],
        "motion_order": [f"{side}_{m}.pos" for side in ("left", "right") for m in MOTOR_NAMES],
        "camera_keys": ["observation.images." + nm for nm in CAMERAS],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("video", "readback", "out"):
        parser.add_argument("--" + arg, type=Path, required=True)
    for arg in ("video-sha256", "readback-sha256"):
        parser.add_argument("--" + arg, required=True)
    args = vars(parser.parse_args(argv))
    out = args.pop("out")
    try:
        result = select_cohort(**args)
        with out.open("xb") as f:
            f.write(canonical_json_line(result))
        print(f"Selected {result['training']['frames']} original training frames")
        return 0
    except (ValueError, OSError, KeyError) as e:
        parser.exit(2, f"generated training cohort refused: {e}\n")


if __name__ == "__main__":
    raise SystemExit(main())
