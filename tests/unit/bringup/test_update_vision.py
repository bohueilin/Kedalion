"""Offline generated camera stream bindings and byte-exact input comparisons."""

import json
import struct
from fractions import Fraction

import numpy as np
import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from tests.unit.bringup.test_update_journal import context, finish, source, update
from tests.unit.bringup.test_update_normalization import CONFIG, STATE, cfg, f32, put

CAMS = tuple("observation.images." + c for c in ("overhead", "wrist_left", "wrist_right"))
VIDEO_PATH = "videos/{video_key}/chunk-{chunk_index:03d}/file-{file_index:03d}.mp4"
TRAIN = "pretrained_model/train_config.json"
DATA = "data/chunk-000/file-000.parquet"
EP = "meta/episodes/chunk-000/file-000.parquet"


def image_bytes(anchors):
    b = bytearray()
    for v in anchors:
        for mean, std in zip((0.485, 0.456, 0.406), (0.229, 0.224, 0.225), strict=True):
            normalized = f32(f32(f32(v / 255) - f32(mean)) / f32(f32(std) + f32(0.25)))
            b.extend(struct.pack("<f", normalized) * 4)
    return bytes(b)


def make(
    root, *, observed=True, terminal=True, equal=False, near=False, shift=False, preceding=False
):
    folder, dataset = root / "phase", root / "original"
    folder.mkdir()
    dataset.mkdir()
    pins = {}

    def source_file(name, doc):
        p = dataset / name
        p.parent.mkdir(parents=True, exist_ok=True)
        pins[name] = put(p, doc)

    originals = source()
    originals[2]["index"] = 5
    for row in originals:
        row["timestamp"] = float(row["frame_index"])
    source_file(DATA, originals)
    ep = {"episode_index": 1, "dataset_from_index": 4, "dataset_to_index": 6, "length": 2}
    pixels, info = {}, {}
    for j, cam in enumerate(CAMS):
        a = 10 if equal else 10 + j
        values = [a, a + 1]
        pixels[cam] = values
        name = VIDEO_PATH.format(video_key=cam, chunk_index=0, file_index=0)
        entries = [[10, values[0]], [12, values[1]]]
        time_base = [1, 2]
        if near and j == 0:
            entries = [[9, values[0]], [11, values[0]], [12, values[1]]]
        if preceding and j == 0:
            time_base = [1, 1000]
            entries = [[4999, values[0]], [6000, values[1]]]
        if shift and j == 0:
            entries[0][1] += 1
        source_file(name, {"camera": cam, "time_base": time_base, "frames": entries})
        for field, v in (
            ("chunk_index", 0),
            ("file_index", 0),
            ("from_timestamp", 5.0),
            ("to_timestamp", 7.0),
        ):
            ep[f"videos/{cam}/{field}"] = v
        info[cam] = {"dtype": "video", "shape": [2, 2, 3], "info": {"is_depth_map": False}}
    source_file(EP, [ep])
    source_file("meta/info.json", {"video_path": VIDEO_PATH, "features": info})
    vp = put(
        folder / "selected-view.json",
        {
            "source_files": pins,
            "schema_id": "kedalion.selected-training-view.v2",
            "session_id": "generated",
            "selected_episode_ids": [1],
        },
    )
    ctx = context(end_step=1, selected_view_sha256=vp, original_parquet_sha256=pins[DATA])
    cp = put(folder / "expected-context.json", ctx)
    config = cfg()
    norm = config["steps"][-1]["config"]
    norm["norm_map"]["VISUAL"] = "MEAN_STD"
    feats = {k: {"type": "VISUAL", "shape": [3, 2, 2]} for k in CAMS}
    norm["features"].update(feats)
    pp = put(root / "process.json", config)
    train = {
        "dataset": {
            "image_transforms": {"enable": False},
            "use_imagenet_stats": True,
            "video_backend": "pyav",
            "return_uint8": False,
            "streaming": False,
        },
        "policy": {"type": "act", "n_obs_steps": 1, "input_features": feats},
        "rename_map": {},
        "tolerance_s": 0.75 if near else 0.1,
    }
    tp = put(root / "train.json", train)
    ip = put(
        folder / "checkpoints.json",
        {"000001": {CONFIG: pp, TRAIN: tp, "pretrained_model/" + STATE: "a" * 64}},
    )
    rec = update(1)
    w = rec["witness"]
    w["rows"][1]["index"] = 5
    w["identity_fields_at_forward"]["index"] = [4, 5]
    for key in ("forward_tensors", "processed_tensors"):
        tensors = w[key]
        tensors["index"]["sha256"] = sha256_hex(struct.pack("<2q", 4, 5))
        for cam in CAMS:
            tensors[cam] = {
                "dtype": "torch.float32",
                "shape": [2, 3, 2, 2],
                "sha256": sha256_hex(image_bytes(pixels[cam])),
            }
    records = [ctx, *([rec] if observed else []), *([finish(step=1)] if terminal else [])]
    raw = b"".join(canonical_json_line(r) for r in records)
    (folder / "journal.jsonl").write_bytes(raw)
    return dict(
        segment_dir=folder,
        context_sha256=cp,
        journal_sha256=sha256_hex(raw),
        inventory_sha256=ip,
        checkpoint_step=1,
        dataset_root=dataset,
        train_config=root / "train.json",
        processor_config=root / "process.json",
    )


def run(kw, monkeypatch):
    from kedalion.bringup import update_vision

    monkeypatch.setattr(update_vision, "_table_rows", lambda blob, columns: json.loads(blob))

    def decode(raw):
        v = json.loads(raw)
        timebase = Fraction(*v["time_base"])
        return {
            "decoder": "generated-test",
            "frames": [(pts, timebase, np.full((2, 2, 3), p, np.uint8)) for pts, p in v["frames"]],
        }

    monkeypatch.setattr(update_vision, "_decode_media", decode)
    return update_vision.audit_vision(**kw)


def test_byte_exact_rgb24_chw_uses_source_episode_offset_and_three_named_cameras(
    tmp_path, monkeypatch
):
    out = run(make(tmp_path), monkeypatch)
    assert out["vision_status"] == "MATCHED_OBSERVED_FORWARD"
    assert out["journal_status"] == "COMPLETE"
    assert out["expected_camera_forwards"] == out["matched_camera_forwards"] == 3
    assert out["camera_pixel_scalars_compared"] == 2 * 3 * 2 * 2 * 3
    for cam in CAMS:
        evidence = out["forwards"][0]["cameras"][cam]
        assert evidence["status"] == "MATCHED"
        assert [r["index"] for r in evidence["frames"]] == [4, 5]
        assert [r["requested_time_s"] for r in evidence["frames"]] == [5, 6]
        assert [r["pts"] for r in evidence["frames"]] == [10, 12]
        assert evidence["frames"][0]["time_base"] == [1, 2]
    assert out["forwards"][0]["pixel_equivalent_camera_groups"] == []


def test_indistinguishable_cameras_report_pixel_equivalence(tmp_path, monkeypatch):
    out = run(make(tmp_path, equal=True), monkeypatch)
    assert out["vision_status"] == "MATCHED_OBSERVED_FORWARD"
    assert out["forwards"][0]["pixel_equivalent_camera_groups"] == [list(CAMS)]
    assert (
        len(
            {r["media_sha256"] for c in out["forwards"][0]["cameras"].values() for r in c["frames"]}
        )
        == 3
    )


def test_withholding_one_source_keeps_the_other_camera_denominators(tmp_path, monkeypatch):
    kw = make(tmp_path)
    (
        kw["dataset_root"] / VIDEO_PATH.format(video_key=CAMS[1], chunk_index=0, file_index=0)
    ).unlink()
    out = run(kw, monkeypatch)
    assert out["vision_status"] == "INCOMPLETE_MEDIA"
    assert out["matched_camera_forwards"] == out["compared_camera_forwards"] == 2
    assert out["expected_camera_forwards"] == 3
    assert out["forwards"][0]["cameras"][CAMS[1]]["status"] == "MEDIA_UNAVAILABLE"


@pytest.mark.parametrize("reason", ["timestamp-tie", "decoded-color", "unbound-media"])
def test_timing_ambiguity_differs_from_pixel_mismatch_and_wrong_bytes(
    tmp_path, monkeypatch, reason
):
    kw = make(tmp_path, near=reason == "timestamp-tie", shift=reason == "decoded-color")
    if reason == "unbound-media":
        p = kw["dataset_root"] / VIDEO_PATH.format(video_key=CAMS[0], chunk_index=0, file_index=0)
        p.write_bytes(p.read_bytes() + b" ")
        with pytest.raises(ValueError, match="pin|digest"):
            run(kw, monkeypatch)
        return
    out = run(kw, monkeypatch)
    cam = out["forwards"][0]["cameras"][CAMS[0]]
    assert out["matched_camera_forwards"] == 2
    if reason == "timestamp-tie":
        assert out["vision_status"] == "INCOMPLETE_MEDIA"
        assert cam["status"] == "TIMESTAMP_UNRESOLVED"
    else:
        assert out["vision_status"] == "VISION_DIFFERS"
        assert cam["status"] == "DIFFERS"


def test_swapped_observed_receipts_do_not_move_the_source_labels(tmp_path, monkeypatch):
    kw = make(tmp_path)
    path = kw["segment_dir"] / "journal.jsonl"
    seq = [json.loads(line) for line in path.read_bytes().splitlines()]
    for slot in ("processed_tensors", "forward_tensors"):
        v = seq[1]["witness"][slot]
        v[CAMS[0]], v[CAMS[1]] = v[CAMS[1]], v[CAMS[0]]
    raw = b"".join(canonical_json_line(row) for row in seq)
    path.write_bytes(raw)
    kw["journal_sha256"] = sha256_hex(raw)
    out = run(kw, monkeypatch)
    assert out["vision_status"] == "VISION_DIFFERS"
    assert out["journal_status"] == "COMPLETE"
    assert [out["forwards"][0]["cameras"][c]["status"] for c in CAMS] == [
        "DIFFERS",
        "DIFFERS",
        "MATCHED",
    ]


def test_unobserved_forward_has_no_comparable_images(tmp_path, monkeypatch):
    out = run(make(tmp_path, observed=False, terminal=False), monkeypatch)
    assert out["vision_status"] == "NO_OBSERVED_FORWARD"
    assert out["expected_camera_forwards"] == out["matched_camera_forwards"] == 0
    assert out["journal_status"] == "INCOMPLETE"


def test_close_frame_from_preceding_episode_cannot_witness_first_selected_frame(
    tmp_path, monkeypatch
):
    out = run(make(tmp_path, preceding=True), monkeypatch)
    assert out["journal_status"] == "COMPLETE"
    assert out["vision_status"] == "INCOMPLETE_MEDIA"
    one = out["forwards"][0]["cameras"][CAMS[0]]
    assert one["status"] == "TIMESTAMP_UNRESOLVED"
    assert "episode" in one["reason"]


@pytest.mark.parametrize("plant", ["augmentation", "imu", "wrong-preset", "uint8", "alias", "pin"])
def test_unsupported_native_pixel_settings_or_pins_refuse(tmp_path, monkeypatch, plant):
    kw = make(tmp_path)
    tr = json.loads(kw["train_config"].read_bytes())
    if plant == "augmentation":
        tr["dataset"]["image_transforms"]["enable"] = True
    if plant == "imu":
        tr["policy"]["n_obs_steps"] = 2
    if plant == "wrong-preset":
        tr["dataset"]["use_imagenet_stats"] = False
    if plant == "uint8":
        tr["dataset"]["return_uint8"] = True
    if plant == "alias":
        kw["checkpoint_step"] = True
    p = kw["segment_dir"] / "checkpoints.json"
    inv = json.loads(p.read_bytes())
    inv["000001"][TRAIN] = put(kw["train_config"], tr)
    kw["inventory_sha256"] = put(p, inv)
    if plant == "pin":
        kw["journal_sha256"] = "e" * 64
    with pytest.raises(ValueError):
        run(kw, monkeypatch)
