"""Native edition joins must survive independent original radians and frame checks."""

import json

import numpy as np
import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from tests.unit.bringup.test_synthetic_relative_dataset import FIELDS, NAMES, inputs, put

DATA = "data/chunk-000/file-000.parquet"
EP = "meta/episodes/chunk-000/file-000.parquet"
CAPTION = "Maintain the initial relative gripperframe displacement in the generated model."


def write_member(path, value):
    if path.suffix == ".parquet":
        # The test's Arrow substitute must preserve the sign of binary32 zero.
        raw = json.dumps(value, allow_nan=False).encode("utf-8")
        path.write_bytes(raw)
        return sha256_hex(raw)
    return put(path, value)


class DiskFixture:
    def __init__(self, root, repo_id, fps, features):
        self.root = root
        self.features = features
        self.fps = fps
        self.root.mkdir()
        self.rows = []
        self.episodes = []
        self.start = 0

    def add_frame(self, frame):
        i = len(self.rows)
        r = {k: (v.tolist() if k in FIELDS else int(v[0])) for k, v in frame.items() if k != "task"}
        r.update(
            index=i,
            episode_index=len(self.episodes),
            frame_index=i - self.start,
            timestamp=float(np.float32((i - self.start) / self.fps)),
            task_index=0,
        )
        self.rows.append(r)

    def save_episode(self):
        stop = len(self.rows)
        self.episodes.append(
            {
                "episode_index": len(self.episodes),
                "length": stop - self.start,
                "dataset_from_index": self.start,
                "dataset_to_index": stop,
                "data/chunk_index": 0,
                "data/file_index": 0,
            }
        )
        self.start = stop

    def finalize(self):
        docs = {
            DATA: self.rows,
            EP: self.episodes,
            "meta/info.json": {
                "features": self.features,
                "fps": self.fps,
                "total_frames": len(self.rows),
                "total_episodes": len(self.episodes),
                "robot_type": "synthetic_so101_relative_model",
            },
            "meta/stats.json": {k: {"count": [len(self.rows)]} for k in FIELDS},
            "meta/tasks.parquet": [
                {
                    "task_index": 0,
                    "task": CAPTION,
                }
            ],
        }
        for name, v in docs.items():
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            write_member(p, v)


def generate(tmp_path, monkeypatch):
    from kedalion.lerobot_adapters import synthetic_relative_dataset as w

    kw, _ = inputs(tmp_path)
    monkeypatch.setattr(w, "_new_dataset", DiskFixture)
    out = tmp_path / "edition"
    w.export_dataset(**kw, out=out)
    kw.update(edition=out, receipt_sha256=sha256_hex((out / "export.json").read_bytes()))
    return kw


def check(kw, monkeypatch):
    from kedalion.bringup import synthetic_relative_readback as m

    monkeypatch.setattr(m, "_parquet_rows", lambda raw, columns, *, frames: json.loads(raw))
    return m.audit_edition(**kw)


def reseal(kw, part, name, change):
    p = kw["edition"] / part / name
    doc = json.loads(p.read_bytes())
    change(doc)
    pin = write_member(p, doc)
    receipt = kw["edition"] / "export.json"
    r = json.loads(receipt.read_bytes())
    r["partitions"][part]["files"][name] = pin
    kw["receipt_sha256"] = put(receipt, r)


def test_inverse_reconciliation_uses_every_coordinate_and_whole_original_group(
    tmp_path, monkeypatch
):
    data = generate(tmp_path, monkeypatch)
    report = check(data, monkeypatch)
    assert report["scope"] == "SIMULATION_ONLY"
    assert report["session_id"] == "generated-test"
    assert report["total_native_frames"] == 18
    assert report["exact_float32_comparisons"] == 18 * 12 * 3
    assert report["model_coordinates"] == NAMES
    train, held = [report["partitions"][p] for p in ("train", "held_out")]
    assert train["source_episodes"] == [0, 1, 2, 3]
    assert held["source_episodes"] == [4, 5]
    assert train["original_groups"] == [0, 1] and held["original_groups"] == [96]
    assert held["source_clipped_frames"] == 2
    assert held["distinct_native_proposal_frames"] == 2
    assert train["inverse_max_abs_error_rad"]["action"]["right_shoulder_pan.pos"] > 0
    assert train["inverse_max_abs_error_rad"]["action"]["left_gripper.pos"] == 0


@pytest.mark.parametrize(
    "wrong",
    [
        "label",
        "state",
        "one_ulp",
        "split",
        "index",
        "time",
        "order",
        "count",
        "extra",
        "pin",
        "receipt",
    ],
)
def test_changed_or_resealed_native_contents_never_become_source_evidence(
    tmp_path, monkeypatch, wrong
):
    kw = generate(tmp_path, monkeypatch)
    if wrong == "label":
        reseal(
            kw,
            "train",
            DATA,
            lambda rows: rows[0].update(action=rows[0]["simulation.proposed_action"]),
        )
    elif wrong == "state":
        reseal(kw, "held_out", DATA, lambda rows: rows[0]["observation.state"].__setitem__(5, 0.0))
    elif wrong == "one_ulp":

        def shifted(rows):
            rows[1]["action"][0] = float(
                np.nextafter(np.float32(rows[1]["action"][0]), np.float32(np.inf))
            )

        reseal(kw, "train", DATA, shifted)
    elif wrong == "split":
        reseal(kw, "held_out", DATA, lambda rows: rows[0].update({"simulation.source_episode": 0}))
    elif wrong == "index":
        reseal(kw, "train", DATA, lambda rows: rows[-1].update(index=0))
    elif wrong == "time":
        reseal(kw, "train", DATA, lambda rows: rows[1].update(timestamp=0.0))
    elif wrong == "order":
        reseal(kw, "train", "meta/info.json", lambda d: d["features"]["action"]["names"].reverse())
    elif wrong == "count":
        reseal(kw, "held_out", "meta/stats.json", lambda d: d["action"].update(count=[18]))
    elif wrong == "extra":
        p = kw["edition"] / "held_out" / "data/chunk-000/file-001.parquet"
        p.write_bytes(canonical_json_line([]))
    elif wrong == "pin":
        kw["plan_sha256"] = "a" * 64
    else:
        p = kw["edition"] / "export.json"
        r = json.loads(p.read_bytes())
        r["partitions"]["held_out"]["episodes"][0]["source_endpoint_frame"] = 2
        kw["receipt_sha256"] = put(p, r)
    with pytest.raises(ValueError):
        check(kw, monkeypatch)


def test_resealed_task_index_must_name_the_generated_objective(tmp_path, monkeypatch):
    kw = generate(tmp_path, monkeypatch)
    reseal(kw, "held_out", "meta/tasks.parquet", lambda d: d[0].update(task="Different objective"))
    with pytest.raises(ValueError, match="task"):
        check(kw, monkeypatch)


def test_extra_receipt_member_cannot_escape_edition(tmp_path, monkeypatch):
    kw = generate(tmp_path, monkeypatch)
    p = kw["edition"] / "export.json"
    receipt = json.loads(p.read_bytes())
    receipt["partitions"]["train"]["files"]["../../source/source.json"] = kw["plan_sha256"]
    kw["receipt_sha256"] = put(p, receipt)
    with pytest.raises(ValueError, match="member"):
        check(kw, monkeypatch)


@pytest.mark.parametrize("member", [DATA, EP])
def test_reordered_parquet_storage_rows_cannot_hide_behind_their_ids(tmp_path, monkeypatch, member):
    kw = generate(tmp_path, monkeypatch)

    def reverse_first_two(rows):
        rows[0], rows[1] = rows[1], rows[0]

    reseal(kw, "train", member, reverse_first_two)
    with pytest.raises(ValueError, match="order"):
        check(kw, monkeypatch)


def test_native_stats_order_can_change_raw_digest_while_numeric_digest_reproduces(
    tmp_path, monkeypatch
):
    kw = generate(tmp_path, monkeypatch)
    before = check(kw, monkeypatch)["partitions"]["train"]
    p = kw["edition"] / "train/meta/stats.json"
    raw = json.dumps(dict(reversed(json.loads(p.read_bytes()).items())), indent=2).encode()
    p.write_bytes(raw)
    receipt = kw["edition"] / "export.json"
    d = json.loads(receipt.read_bytes())
    d["partitions"]["train"]["files"]["meta/stats.json"] = sha256_hex(raw)
    kw["receipt_sha256"] = put(receipt, d)
    after = check(kw, monkeypatch)["partitions"]["train"]
    assert before["native_stats_file_sha256"] != after["native_stats_file_sha256"]
    assert before["native_stats_canonical_sha256"] == after["native_stats_canonical_sha256"]
