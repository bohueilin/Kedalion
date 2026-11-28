"""Independently reconstruct CPU motion tensors from original generated rows."""

import copy
import json
import struct

import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from tests.unit.bringup.test_update_journal import EVENTS, context, finish, source, update

MOTION = ("observation.state", "action")
CONFIG = "pretrained_model/policy_preprocessor.json"
STATE = "policy_preprocessor_step_3_normalizer_processor.safetensors"


def put(path, doc):
    raw = canonical_json_line(doc)
    path.write_bytes(raw)
    return sha256_hex(raw)


def cfg():
    return {
        "name": "policy_preprocessor",
        "steps": [
            {"registry_name": "rename_observations_processor", "config": {"rename_map": {}}},
            {"registry_name": "to_batch_processor", "config": {}},
            {"registry_name": "device_processor", "config": {"device": "cpu", "float_dtype": None}},
            {
                "registry_name": "normalizer_processor",
                "state_file": STATE,
                "config": {
                    "eps": 0.25,
                    "features": {
                        "observation.state": {"type": "STATE", "shape": [12]},
                        "action": {"type": "ACTION", "shape": [12]},
                    },
                    "norm_map": {"STATE": "MEAN_STD", "ACTION": "MEAN_STD"},
                },
            },
        ],
    }


def statistics():
    return {
        k: {"mean": [2.25 + i * 0.01 for i in range(12)], "std": [0.0, *[1.5] * 11]} for k in MOTION
    }


def f32(v):
    return struct.unpack("<f", struct.pack("<f", v))[0]


def expected_tensor(rows, key, stats):
    raw_key = "raw_target_sequence" if key == "action" else "raw_observation_state"
    vectors = (
        [v for r in rows for v in r[raw_key]] if key == "action" else [r[raw_key] for r in rows]
    )
    payload = bytearray()
    for vector in vectors:
        for i, v in enumerate(vector):
            numerator = f32(f32(v) - f32(stats[key]["mean"][i]))
            denominator = f32(f32(stats[key]["std"][i]) + f32(0.25))
            payload.extend(struct.pack("<f", numerator / denominator))
    return sha256_hex(payload)


def make(tmp_path, *, events=EVENTS, terminal=True):
    originals = tmp_path / "source.parquet"
    shard = put(originals, source())
    stats = tmp_path / "stats.json"
    sp = put(stats, statistics())
    view = {
        "schema_id": "kedalion.selected-training-view.v2",
        "session_id": "generated-fixture",
        "selected_episode_ids": [1],
        "stats_sha256": sp,
        "source_files": {"data/chunk-000/file-000.parquet": shard},
    }
    vp = put(tmp_path / "selected-view.json", view)
    ctx = context(end_step=1, selected_view_sha256=vp, original_parquet_sha256=shard)
    cp = put(tmp_path / "expected-context.json", ctx)
    proc = tmp_path / "policy_preprocessor.json"
    pp = put(proc, cfg())
    ip = put(
        tmp_path / "checkpoints.json",
        {"000001": {CONFIG: pp, "pretrained_model/" + STATE: "a" * 64}},
    )
    rec = update(1, events)
    w = rec["witness"]
    for key in MOTION:
        value = expected_tensor(w["rows"], key, statistics())
        w["processed_tensors"][key]["sha256"] = value
        if "forward_tensors" in w:
            w["forward_tensors"][key]["sha256"] = value
    rows = [ctx, rec] + ([finish(step=1)] if terminal else [])
    raw = b"".join(canonical_json_line(r) for r in rows)
    (tmp_path / "journal.jsonl").write_bytes(raw)
    return {
        "segment_dir": tmp_path,
        "context_sha256": cp,
        "journal_sha256": sha256_hex(raw),
        "inventory_sha256": ip,
        "checkpoint_step": 1,
        "original_parquet": originals,
        "selected_stats": stats,
        "processor_config": proc,
    }


def run(kw, monkeypatch):
    from kedalion.bringup import update_normalization

    # The native replay separately exercises the real Parquet adapter. Here the substitute
    # returns the generated source rows only after production code verifies their bytes.
    monkeypatch.setattr(update_normalization, "_decode_original", json.loads)
    return update_normalization.audit_motion(**kw)


def test_original_floats_reproduce_both_forward_tensors_and_include_padded_targets(
    tmp_path, monkeypatch
):
    report = run(make(tmp_path), monkeypatch)
    assert report["normalization_status"] == "MATCHED_OBSERVED_FORWARD"
    assert report["journal_status"] == "COMPLETE"
    assert report["compared_forwards"] == report["matched_forwards"] == 1
    assert report["matched_completed_updates"] == 1
    assert report["selected_stats_sha256"] == sha256_hex((tmp_path / "stats.json").read_bytes())
    assert report["saved_normalizer_state"]["read_status"] == "DIGEST_ONLY"
    assert report["image_observations"] == "UNVERIFIED"
    assert report["motion_fields"]["observation.state"]["scalars_compared"] == 24
    assert report["motion_fields"]["action"]["scalars_compared"] == 48
    assert report["forwards"][0]["rows"] == 2
    assert report["forwards"][0]["padded_targets"] == 1


@pytest.mark.parametrize("key", MOTION)
def test_consistently_changed_processed_and_forward_receipts_still_disagree_with_source(
    tmp_path, monkeypatch, key
):
    kw = make(tmp_path)
    p = tmp_path / "journal.jsonl"
    rows = [json.loads(line) for line in p.read_bytes().splitlines()]
    for source_key in ("forward_tensors", "processed_tensors"):
        rows[1]["witness"][source_key][key]["sha256"] = "f" * 64
    raw = b"".join(canonical_json_line(r) for r in rows)
    p.write_bytes(raw)
    kw["journal_sha256"] = sha256_hex(raw)
    out = run(kw, monkeypatch)
    assert out["normalization_status"] == "MOTION_DIFFERS"
    assert out["journal_status"] == "COMPLETE" and out["matched_completed_updates"] == 0
    assert out["forwards"][0]["motion"][key]["observed_sha256"] == "f" * 64
    assert out["forwards"][0]["motion"][key]["matches"] is False
    assert out["motion_fields"][key]["matched_forwards"] == 0


@pytest.mark.parametrize("events,expected", [(EVENTS[:2], 0), (EVENTS[:4], 1), (EVENTS, 1)])
def test_prefix_preserves_forward_and_process_denominators(tmp_path, monkeypatch, events, expected):
    out = run(make(tmp_path, events=events, terminal=False), monkeypatch)
    assert out["journal_status"] == "INCOMPLETE"
    assert out["compared_forwards"] == out["matched_forwards"] == expected
    assert out["normalization_status"] == (
        "MATCHED_OBSERVED_FORWARD" if expected else "NO_OBSERVED_FORWARD"
    )
    assert out["matched_completed_updates"] == int(events == EVENTS)


@pytest.mark.parametrize(
    "key",
    [
        "stats.json",
        "policy_preprocessor.json",
        "checkpoints.json",
        "journal.jsonl",
        "selected-view.json",
        "expected-context.json",
        "source.parquet",
    ],
)
def test_changed_input_bytes_refuse(tmp_path, monkeypatch, key):
    kw = make(tmp_path)
    p = tmp_path / key
    p.write_bytes(p.read_bytes() + b" ")
    with pytest.raises(ValueError):
        run(kw, monkeypatch)


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["steps"][0]["config"].update(rename_map={"observation.state": "other"}),
        lambda d: d["steps"].insert(2, copy.deepcopy(d["steps"][0])),
        lambda d: d["steps"][2]["config"].update(device="mps"),
        lambda d: d["steps"][-1]["config"]["norm_map"].update(STATE="MIN_MAX"),
        lambda d: d["steps"][-1]["config"]["features"]["action"].update(shape=[1]),
        lambda d: d["steps"][-1]["config"].update(eps=False),
        lambda d: d["steps"][-1]["config"].update(normalize_observation_keys=[]),
        lambda d: d["steps"][-1].update(state_file="../other.safetensors"),
    ],
)
def test_supported_processor_operations_are_explicit(tmp_path, monkeypatch, change):
    kw = make(tmp_path)
    p = kw["processor_config"]
    conf = cfg()
    change(conf)
    pin = put(p, conf)
    inventory = tmp_path / "checkpoints.json"
    ck = json.loads(inventory.read_bytes())
    ck["000001"][CONFIG] = pin
    kw["inventory_sha256"] = put(inventory, ck)
    with pytest.raises(ValueError):
        run(kw, monkeypatch)


def test_checkpoint_context_cannot_relabel_later_observed_updates(tmp_path, monkeypatch):
    kw = make(tmp_path)
    kw["checkpoint_step"] = True
    with pytest.raises(ValueError, match="checkpoint"):
        run(kw, monkeypatch)


@pytest.mark.parametrize("scalar", ["float32", "float64"])
def test_original_arrow_motion_vectors_have_supported_native_precision(scalar):
    pa = pytest.importorskip("pyarrow")
    import pyarrow.parquet as pq

    from kedalion.bringup.update_normalization import _decode_original

    rows = source()
    columns = {
        k: pa.array([r[k] for r in rows], type=pa.int64())
        for k in ("episode_index", "frame_index", "index")
    }
    columns.update(
        {
            k: pa.array([r[k] for r in rows], type=pa.list_(pa.type_for_alias(scalar)))
            for k in MOTION
        }
    )
    buf = pa.BufferOutputStream()
    pq.write_table(pa.table(columns), buf)
    raw = buf.getvalue().to_pybytes()
    if scalar == "float64":
        with pytest.raises(ValueError, match="float32"):
            _decode_original(raw)
    else:
        assert _decode_original(raw) == rows
