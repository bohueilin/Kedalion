"""The native video writer joins raw pixels to the original vectors and split once."""

import json

import numpy as np
import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from tests.unit.bringup.test_synthetic_relative_readback import CAPTION, DATA, generate, put

CAMS = ("virtual_wide_minus", "virtual_wide_plus", "virtual_top")


def video_input(tmp_path, monkeypatch, change=None):
    original = generate(tmp_path, monkeypatch)
    folder = tmp_path / "rasters"
    folder.mkdir()
    ed = json.loads((original["edition"] / "export.json").read_bytes())
    anchors = []
    pixels = []
    for part in ("train", "held_out"):
        for ep in ed["partitions"][part]["episodes"]:
            for frame in range(ep["source_endpoint_frame"]):
                i = len(anchors)
                px = np.stack([np.full((6, 8, 3), i + c * 27, np.uint8) for c in range(3)])
                pixels.append(px)
                anchors.append(
                    {
                        "raster_index": i,
                        "partition": part,
                        "native_episode": ep["native_episode"],
                        "source_episode": ep["source_episode"],
                        "group": ep["group"],
                        "direction": ep["direction"],
                        "source_frame": frame,
                        "rgb_sha256": {
                            nm: sha256_hex(px[c].tobytes()) for c, nm in enumerate(CAMS)
                        },
                    }
                )
    if change == "pointer":
        anchors[-1]["source_episode"] = 0
    if change == "missing":
        anchors.pop()
        pixels.pop()
    if change == "swapped":
        pixels[0] = pixels[0][[1, 0, 2]]
    if change == "reordered":
        anchors[1], anchors[2] = anchors[2], anchors[1]
    frames = b"".join(canonical_json_line(x) for x in anchors)
    (folder / "frames.jsonl").write_bytes(frames)
    np.save(folder / "rgb.npy", np.array(pixels))
    r = {
        "schema_id": "kedalion.synthetic-relative-rasters.v1",
        "scope": "SIMULATION_ONLY",
        "source_anchors": len(anchors),
        "image_count": 3 * len(anchors),
        "view_order": list(CAMS),
        "views": {c: {"size_px": [8, 6]} for c in CAMS},
        "vector_edition_sha256": original["receipt_sha256"],
        "files": {
            name: sha256_hex((folder / name).read_bytes()) for name in ("frames.jsonl", "rgb.npy")
        },
    }
    if change == "names":
        r["view_order"][2] = "wrist"
    pin = put(folder / "raster.json", r)
    plan = tmp_path / "codec.json"
    plan_pin = put(
        plan,
        {
            "schema_id": "kedalion.synthetic-relative-video-plan.v1",
            "scope": "SIMULATION_ONLY",
            "vector_edition_sha256": original["receipt_sha256"],
            "raster_receipt_sha256": pin,
            "codec": {"vcodec": "libsvtav1", "pix_fmt": "yuv420p", "g": 2, "crf": 30},
        },
    )
    return dict(
        plan=plan,
        plan_sha256=plan_pin,
        vector_edition=original["edition"],
        raster=folder,
        out=tmp_path / "video",
    ), anchors


def writer(m, monkeypatch, records):
    class Recorder:
        def __init__(self, root, repo_id, features):
            self.root = root
            root.mkdir()
            self.rows = []
            self.ep = []
            self.repo_id = repo_id
            self.features = features

        def add_frame(self, f):
            self.ep.append(f)

        def save_episode(self, parallel_encoding):
            assert parallel_encoding is False
            self.rows.append(self.ep)
            self.ep = []

        def finalize(self):
            assert not self.ep
            put(self.root / "fixture.json", {"episodes": len(self.rows)})
            records[self.root.name] = self

    monkeypatch.setattr(
        m, "_new_video", lambda root, repo, fps, features, codec: Recorder(root, repo, features)
    )
    monkeypatch.setattr(m, "_parquet_rows", lambda raw, columns, *, frames: json.loads(raw))


def test_native_rgb_joins_raster_to_original_vectors_and_episodes(tmp_path, monkeypatch):
    from kedalion.lerobot_adapters import synthetic_relative_video as m

    kw, anchors = video_input(tmp_path, monkeypatch)
    records = {}
    writer(m, monkeypatch, records)
    result = m.encode_edition(**kw)
    assert result["scope"] == "SIMULATION_ONLY" and len(anchors) == 18
    for part, num_ep in (("train", 4), ("held_out", 2)):
        record = records[part]
        assert len(record.rows) == num_ep
        assert set(record.features) == set(m._features()) | {
            "observation.images." + c for c in CAMS
        }
        old = json.loads((kw["vector_edition"] / part / DATA).read_bytes())
        for row, original in zip((f for ep in record.rows for f in ep), old, strict=True):
            for key in ("action", "observation.state", "simulation.proposed_action"):
                assert np.array_equal(row[key], np.asarray(original[key], np.float32))
            assert row["simulation.source_episode"].tolist() == [
                original["simulation.source_episode"]
            ]
            assert row["task"] == CAPTION
            anchor = next(
                r
                for r in anchors
                if r["source_episode"] == original["simulation.source_episode"]
                and r["source_frame"] == original["frame_index"]
            )
            assert {
                c: sha256_hex(row["observation.images." + c].tobytes()) for c in CAMS
            } == anchor["rgb_sha256"]
        assert result["partitions"][part]["frames"] == 3 * num_ep
    assert sha256_hex((kw["out"] / "video.json").read_bytes()) == sha256_hex(
        canonical_json_line(result)
    )
    with pytest.raises(FileExistsError):
        m.encode_edition(**kw)


@pytest.mark.parametrize("change", ["pointer", "missing", "swapped", "reordered", "names"])
def test_resealed_raster_errors_cannot_publish(tmp_path, monkeypatch, change):
    from kedalion.lerobot_adapters import synthetic_relative_video as m

    kw, _ = video_input(tmp_path, monkeypatch, change)
    writer(m, monkeypatch, {})
    with pytest.raises(ValueError):
        m.encode_edition(**kw)
    assert not kw["out"].exists()


def test_vector_member_mutation_and_unpinned_camera_plan_refused(tmp_path, monkeypatch):
    from kedalion.lerobot_adapters import synthetic_relative_video as m

    kw, _ = video_input(tmp_path, monkeypatch)
    writer(m, monkeypatch, {})
    data = kw["vector_edition"] / "train" / DATA
    data.write_bytes(data.read_bytes() + b" ")
    with pytest.raises(ValueError, match="digest|pin|member"):
        m.encode_edition(**kw)
    kw["plan"].write_bytes(kw["plan"].read_bytes() + b" ")
    with pytest.raises(ValueError, match="digest"):
        m.encode_edition(**kw)
    assert not kw["out"].exists()
