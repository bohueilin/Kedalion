"""Generated two-arm source labels, native edition identities and write lifecycle."""

import hashlib
import json
import math

import numpy as np
import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex

MOTORS = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")
NAMES = [f"{side}_{m}.pos" for side in ("left", "right") for m in MOTORS]
FIELDS = ("observation.state", "action", "simulation.proposed_action")


def put(path, value):
    blob = canonical_json_line(value)
    path.write_bytes(blob)
    return sha256_hex(blob)


def inputs(root, *, plant=None):
    source = root / "source"
    source.mkdir()
    model = root / "so101.xml"
    model.write_text(
        '<mujoco><compiler angle="radian"/><worldbody><body>'
        + "".join(
            f'<joint name="{m}" type="hinge" range="{lo} {hi}"/>'
            for m, (lo, hi) in zip(MOTORS, [(-1, 1)] * 4 + [(-1, 2), (-0.2, 1.8)], strict=True)
        )
        + "</body></worldbody></mujoco>"
    )
    proto = root / "protocol.json"
    pp = put(proto, {"scope": "SIMULATION_ONLY", "population": "PCG64(61200+g) draws six starts"})
    groups = np.repeat(np.array([0, 1, 96]), 2)
    directions = np.tile([-1, 1], 3)
    paired = np.zeros((6, 4, 12))
    proposed = np.zeros((6, 4, 3))
    applied = proposed.copy()
    clipped = np.zeros((6, 4, 3), dtype=bool)
    after = np.zeros_like(proposed)
    for i, d in enumerate(directions):
        q = np.array([0.9, 0.0, 0.0])
        for t in range(4):
            donor = np.array([d * 0.1 * t, 0.1, -0.2])
            paired[i, t] = np.r_[donor, q, [0.0, 0.1, -0.2], [0.9, 0, 0]]
            proposed[i, t] = np.array([0.3 if t == 0 else -0.1, 0.02, 0.0])
            target = q + proposed[i, t]
            bounded = np.clip(target, -1, 1)
            applied[i, t] = bounded - q
            clipped[i, t] = target != bounded
            q = q + applied[i, t]
            after[i, t] = q
    arrays = dict(
        paired=paired,
        proposed=proposed,
        applied=applied,
        labels=applied.copy(),
        clipped=clipped,
        right_after=after,
        group=groups,
        direction=directions,
        train_mask=groups < 96,
    )
    if plant is not None:
        plant(arrays)
    np.savez_compressed(source / "generated.npz", **arrays)
    archive = sha256_hex((source / "generated.npz").read_bytes())
    mp = sha256_hex(model.read_bytes())
    sr = put(
        source / "source.json",
        {
            "scope": "SIMULATION_ONLY",
            "protocol_sha256": pp,
            "archive_sha256": archive,
            "model_files": {"so101.xml": mp},
            "mujoco_version": "3.17.0",
            "numpy_version": "generated-test",
            "groups": 3,
            "episodes": 6,
            "ticks_per_episode": 4,
            "fields": {
                k: {
                    "shape": list(v.shape),
                    "dtype": str(v.dtype),
                    "bytes_sha256": hashlib.sha256(v.tobytes()).hexdigest(),
                }
                for k, v in arrays.items()
            },
        },
    )
    plan = root / "plan.json"
    pin = put(
        plan,
        {
            "schema_id": "kedalion.synthetic-relative-export.v1",
            "scope": "SIMULATION_ONLY",
            "session_id": "generated-test",
            "groups": {"train": [0, 1], "held_out": [96]},
            "seed_base": 61200,
            "export_fps": 30,
            "domain": "generated free-space full response",
            "source_receipt_sha256": sr,
            "protocol_sha256": pp,
            "model_xml_sha256": mp,
            "source_npz_sha256": archive,
        },
    )
    return dict(
        plan=plan, plan_sha256=pin, source_dir=source, protocol=proto, model_xml=model
    ), arrays


class FakeDataset:
    def __init__(self, root, ledger):
        self.root = root
        root.mkdir()
        self.episodes = []
        self.buffer = []
        self.ledger = ledger

    def add_frame(self, frame):
        self.buffer.append(frame)

    def save_episode(self):
        self.episodes.append(self.buffer)
        self.buffer = []

    def finalize(self):
        self.ledger.append(("finalized", len(self.episodes)))
        (self.root / "generated-fixture.json").write_text(str(len(self.episodes)))


def launch(tmp_path, kw, monkeypatch, *, fail=False):
    from kedalion.lerobot_adapters import synthetic_relative_dataset as m

    opened = {}
    lifecycle = []

    def create(root, repo_id, fps, features):
        assert fps == 30
        lifecycle.append(("opened", root.name))
        if fail and root.name == "held_out":
            raise RuntimeError("planted held-out writer error")
        obj = FakeDataset(root, lifecycle)
        opened[root.name] = (obj, features, repo_id)
        return obj

    monkeypatch.setattr(m, "_new_dataset", create)
    report = m.export_dataset(**kw, out=tmp_path / "export")
    return report, opened, lifecycle


def test_whole_groups_two_independent_native_roots_and_only_adjacent_observed_targets(
    tmp_path, monkeypatch
):
    kw, arr = inputs(tmp_path)
    out, opened, life = launch(tmp_path, kw, monkeypatch)
    assert out["scope"] == "SIMULATION_ONLY" and out["session_id"] == "generated-test"
    assert life == [("opened", "train"), ("finalized", 4), ("opened", "held_out"), ("finalized", 2)]
    assert (tmp_path / "export/export.json").is_file()
    train, held = out["partitions"]["train"], out["partitions"]["held_out"]
    assert (train["frames"], held["frames"]) == (12, 6)
    assert [e["source_episode"] for e in train["episodes"]] == [0, 1, 2, 3]
    assert [e["source_episode"] for e in held["episodes"]] == [4, 5]
    assert [e["native_episode"] for e in held["episodes"]] == [0, 1]
    assert train["episodes"][0]["source_endpoint_frame"] == 3
    assert (
        train["episodes"][0]["native_global_from"] == 0
        and train["episodes"][0]["native_global_to"] == 3
    )
    assert held["episodes"][0]["group_seed"] == 61296
    assert train["repo_id"] != held["repo_id"]
    ds, features, _ = opened["train"]
    assert all(features[k]["names"] == NAMES for k in FIELDS)
    row = ds.episodes[0][0]
    assert all(row[k].dtype == np.float32 and row[k].shape == (12,) for k in FIELDS)
    state, action, proposed = (row[k] for k in FIELDS)
    assert state[4] == np.float32(math.degrees(0.5)) and state[5] == 50.0
    assert action[0] == np.float32(math.degrees(arr["paired"][0, 1, 0]))
    assert action[6] == np.float32(math.degrees(1.0))
    assert proposed[6] == np.float32(math.degrees(1.2))
    assert int(row["simulation.source_episode"][0]) == 0
    assert int(row["simulation.source_frame"][0]) == 0
    assert int(row["simulation.direction"][0]) == -1
    assert int(opened["held_out"][0].episodes[0][0]["simulation.group"][0]) == 96


@pytest.mark.parametrize(
    "kind",
    [
        "leak",
        "single-twin",
        "roles",
        "shape",
        "continuity",
        "projection",
        "seed",
        "model",
        "source",
        "output",
    ],
)
def test_refusals_leave_no_native_dataset(tmp_path, monkeypatch, kind):
    def plant(a):
        if kind == "single-twin":
            a["direction"][1] = -1
        if kind == "roles":
            a["train_mask"][0] = False
        if kind == "shape":
            a["right_after"] = a["right_after"][:, :, :2]
        if kind == "continuity":
            a["paired"][0, -1, 3] += 0.01
        if kind == "projection":
            a["applied"][0, 0, 0] = 0.3

    kw, _ = inputs(tmp_path, plant=plant)
    if kind in ("leak", "seed"):
        p = kw["plan"]
        plan = json.loads(p.read_bytes())
        if kind == "leak":
            plan["groups"] = {"train": [0, 96], "held_out": [1]}
        else:
            plan["seed_base"] = 61201
        kw["plan_sha256"] = put(p, plan)
    if kind == "model":
        kw["model_xml"].write_bytes(kw["model_xml"].read_bytes() + b" ")
    if kind == "source":
        (kw["source_dir"] / "generated.npz").write_bytes(b"other bytes")
    if kind == "output":
        (tmp_path / "export").mkdir()
    with pytest.raises((ValueError, FileExistsError)):
        launch(tmp_path, kw, monkeypatch)
    assert not (tmp_path / "export/export.json").exists()


def test_second_native_writer_failure_never_publishes_partial_split(tmp_path, monkeypatch):
    kw, _ = inputs(tmp_path)
    with pytest.raises(RuntimeError, match="held-out writer"):
        launch(tmp_path, kw, monkeypatch, fail=True)
    assert not (tmp_path / "export").exists()
