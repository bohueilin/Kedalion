"""Codec comparisons distinguish original and decoded pixels, including ambiguous view identity."""

from fractions import Fraction

import numpy as np
import pytest

from kedalion.evidence.canonical import sha256_hex

NAMES = ("virtual_wide_minus", "virtual_wide_plus", "virtual_top")


def inputs(*, same=False):
    from kedalion.lerobot_adapters.synthetic_video_audit import CAMERA_KEYS

    orig = np.stack(
        [
            np.stack([np.full((4, 6, 3), t + (0 if same else c * 70), np.uint8) for c in range(3)])
            for t in range(4)
        ]
    )
    rows = []
    native = []
    episodes = []
    streams = {}
    for c, key in enumerate(CAMERA_KEYS):
        stream = f"videos/{key}/chunk-000/file-000.mp4"
        streams[stream] = [(512 * t, Fraction(1, 15360), orig[t, c] + 1) for t in range(4)]
    for i in range(4):
        r = {
            "index": i,
            "episode_index": i // 2,
            "frame_index": i % 2,
            "timestamp": float(np.float32((i % 2) / 30)),
            "task_index": 0,
            "simulation.source_episode": 96 + i // 2,
            "simulation.source_frame": i % 2,
            "simulation.group": 48,
            "simulation.direction": -1 if i < 2 else 1,
        }
        for k in ("action", "observation.state", "simulation.proposed_action"):
            r[k] = np.arange(12, dtype=np.float32).tolist()
        rows.append(r)
        native.append({k: (orig[i, c] + 1).transpose(2, 0, 1) for c, k in enumerate(CAMERA_KEYS)})
    for ep in range(2):
        m = {
            "episode_index": ep,
            "length": 2,
            "dataset_from_index": 2 * ep,
            "dataset_to_index": 2 * ep + 2,
        }
        for key in CAMERA_KEYS:
            m.update(
                {
                    "videos/" + key + "/chunk_index": 0,
                    "videos/" + key + "/file_index": 0,
                    "videos/" + key + "/from_timestamp": 2 * ep / 30,
                    "videos/" + key + "/to_timestamp": (2 * ep + 2) / 30,
                }
            )
        episodes.append(m)
    anchors = [
        {
            "raster_index": i,
            "partition": "held_out",
            "native_episode": i // 2,
            "source_episode": 96 + i // 2,
            "source_frame": i % 2,
            "group": 48,
            "direction": -1 if i < 2 else 1,
            "rgb_sha256": {nm: sha256_hex(orig[i, c].tobytes()) for c, nm in enumerate(NAMES)},
        }
        for i in range(4)
    ]
    return dict(
        part="held_out",
        fps=30,
        vector_rows=rows,
        video_rows=[r.copy() for r in rows],
        episodes=episodes,
        raw_rgb=orig,
        anchors=anchors,
        streams=streams,
        native_item=native.__getitem__,
    )


def test_codec_loss_is_reported_and_exact_decoded_native_matches():
    from kedalion.lerobot_adapters.synthetic_video_audit import audit_partition

    src = inputs()
    r = audit_partition(**src)
    assert (
        r["native_frames"],
        r["decoded_camera_frames"],
        r["native_exact_camera_frames"],
        r["vector_float32_values"],
    ) == (4, 12, 12, 144)
    for name in NAMES:
        m = r["streams"][name]
        assert (m["max_abs_channel_error"], m["mean_abs_channel_error"]) == (1, 1)
        assert m["closest_raw_views"] == [name]
        assert len(m["absolute_error_by_raw_view"]) == 3
    assert r["frames"][2]["source_episode"] == 97 and r["frames"][2]["source_frame"] == 0
    assert r["frames"][2]["images"][NAMES[0]]["pts"] == 1024
    assert (
        r["frames"][2]["images"][NAMES[0]]["rgb24_sha256"]
        != src["anchors"][2]["rgb_sha256"][NAMES[0]]
    )


@pytest.mark.parametrize(
    "mut",
    [
        "duplicate_pts",
        "shift_pts",
        "bad_interval",
        "missing_frame",
        "extra_stream",
        "wrong_native",
        "new_vectors",
        "wrong_anchor",
        "raw_digest",
        "unused_source",
        "native_order",
    ],
)
def test_incomplete_or_changed_evidence_refuses(mut):
    from kedalion.lerobot_adapters.synthetic_video_audit import CAMERA_KEYS, audit_partition

    src = inputs()
    stream = next(iter(src["streams"].values()))
    if mut == "duplicate_pts":
        stream[1] = (0, *stream[1][1:])
    if mut == "shift_pts":
        stream[1] = (513, *stream[1][1:])
    if mut == "bad_interval":
        src["episodes"][1]["videos/" + CAMERA_KEYS[0] + "/from_timestamp"] = 0.0
    if mut == "missing_frame":
        stream.pop()
    if mut == "extra_stream":
        src["streams"]["videos/extra.mp4"] = stream
    if mut == "wrong_native":
        src["native_item"] = lambda i: {k: np.zeros((3, 4, 6), np.uint8) for k in CAMERA_KEYS}
    if mut == "new_vectors":
        src["video_rows"][1]["action"] = [0.0] + [22.0] * 11
    if mut == "wrong_anchor":
        src["anchors"][1]["source_episode"] += 1
    if mut == "raw_digest":
        src["anchors"][1]["rgb_sha256"][NAMES[0]] = "e" * 64
    if mut == "unused_source":
        src["anchors"].append(src["anchors"][-1])
    if mut == "native_order":
        src["video_rows"].reverse()
    with pytest.raises(ValueError):
        audit_partition(**src)


def test_relabelled_stream_and_native_reader_bindings_still_expose_source_swap():
    from kedalion.lerobot_adapters.synthetic_video_audit import CAMERA_KEYS, audit_partition

    src = inputs()
    keys = list(src["streams"])
    src["streams"][keys[0]], src["streams"][keys[1]] = (
        src["streams"][keys[1]],
        src["streams"][keys[0]],
    )
    read = src["native_item"]

    def swapped(i):
        x = read(i).copy()
        x[CAMERA_KEYS[0]], x[CAMERA_KEYS[1]] = x[CAMERA_KEYS[1]], x[CAMERA_KEYS[0]]
        return x

    report = audit_partition(**(src | {"native_item": swapped}))
    assert report["streams"][NAMES[0]]["closest_raw_views"] == [NAMES[1]]
    assert report["streams"][NAMES[1]]["closest_raw_views"] == [NAMES[0]]
    assert report["native_exact_camera_frames"] == 12


def test_identical_raw_views_leave_all_camera_assignments_tied():
    from kedalion.lerobot_adapters.synthetic_video_audit import audit_partition

    report = audit_partition(**inputs(same=True))
    for m in report["streams"].values():
        assert m["closest_raw_views"] == list(NAMES)
