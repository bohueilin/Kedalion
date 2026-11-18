"""Replay a LeRobot v3 scalar-vector data shard against a captured Gate 1 sidecar."""

import json
import struct

import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.evidence.sidecar_bus import MOTOR_NAMES

KEYS = [f"{arm}_{name}.pos" for arm in ("left", "right") for name in MOTOR_NAMES]
ACTION = "action"
STATE = "observation.state"


def f32(n):
    return struct.unpack("f", struct.pack("f", n))[0]


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical_json_line(obj))


def plant(tmp, *, damage=None, parquet=False):
    session, dataset = tmp / "session", tmp / "dataset"
    keys = list(reversed(KEYS))
    info = {
        "codebase_version": "v3.0",
        "data_path": "data/chunk-{chunk_index:03d}/file-{file_index:03d}.parquet",
        "features": {
            feature: {"dtype": "float32", "names": names, "shape": [12]}
            for feature, names in ((ACTION, keys), (STATE, KEYS))
        },
    }
    raw, stored = [], []
    for i in range(4):
        q = {k: 0.11 + i + j / 17 for j, k in enumerate(KEYS)}
        a = {k: v + 1 for k, v in q.items()}
        sent = dict(a)
        if i:
            sent[KEYS[0]] += 2.25
        row = {
            "tick": i,
            "phase": "record",
            "episode_index": 4,
            "q_follower": q,
            "a_raw": a,
            "a_clamped": sent,
            "read_error": None,
            "t_bus_read_start": 100 + 10 * i,
            "t_bus_read_end": 102 + 10 * i,
            "t_send_start": 103 + 10 * i,
            "t_send_end": 104 + 10 * i,
        }
        raw.append(row)
        label = dict(sent if i == 2 else a)
        if i == 3:
            label[KEYS[0]] += 5
        stored.append(
            {
                "episode_index": 4,
                "frame_index": i,
                "index": 17 + i,
                ACTION: [f32(label[k]) for k in keys],
                STATE: [f32(q[k]) for k in KEYS],
            }
        )
    # Same data shard may contain another episode.
    stored.append(stored[-1] | {"episode_index": 5, "frame_index": 0, "index": 21})
    meta = [
        {
            "episode_index": 4,
            "length": 4,
            "meta/episodes/chunk_index": 0,
            "meta/episodes/file_index": 3,
            "data/chunk_index": 1,
            "data/file_index": 2,
            "dataset_from_index": 17,
            "dataset_to_index": 21,
        }
    ]
    lock = {"session_id": "s-example", "locks": {"wrist_left": {"written": {"gain": 1}}}}
    if damage == "missing_read_error":
        del raw[0]["read_error"]
    if damage == "reversed_read":
        raw[-1]["t_send_start"] = 1
    if damage == "overlap":
        raw[1]["t_bus_read_start"] = 101
    if damage == "meta_self":
        meta[0]["meta/episodes/file_index"] = 8
    if damage == "raw_index":
        raw[2]["tick"] = 1
    if damage == "raw_phase":
        raw[0]["phase"] = "reset"
    if damage == "uncaptured":
        raw[1]["t_send_end"] = None
    if damage == "nonfinite":
        raw[1]["a_raw"][KEYS[0]] = "nan"
    if damage == "bool_value":
        raw[1]["q_follower"][KEYS[0]] = True
    if damage == "float32_overflow":
        raw[1]["a_raw"][KEYS[0]] = 1.0e39
    if damage == "stored_short":
        stored.pop(2)
    if damage == "frame_swap":
        stored[1], stored[2] = stored[2], stored[1]
    if damage == "wrong_global":
        stored[1]["index"] = 0
    if damage == "bool_index":
        stored[1]["frame_index"] = True
    if damage == "duplicate_meta":
        meta.append(meta[0])
    if damage == "wrong_ref":
        meta[0]["data/file_index"] = 7
    if damage == "extent":
        meta[0]["dataset_to_index"] = 20
    if damage == "feature_names":
        info["features"][ACTION]["names"][2] = keys[0]
    if damage == "feature_dtype":
        info["features"][STATE]["dtype"] = "int32"
    if damage == "bad_version":
        info["codebase_version"] = "v2.1"
    if damage == "state_mismatch":
        stored[1][STATE][3] = f32(stored[1][STATE][3] + 1)
    if damage == "wrong_lock":
        write(session / "photometric_lock.json", lock | {"session_id": "foreign"})
    else:
        write(session / "photometric_lock.json", lock)
    write(dataset / "meta/photometric_lock.json", lock)
    info_file = dataset / "meta/info.json"
    write(info_file, info)
    p = session / "sidecar/episode_000004.jsonl"
    p.parent.mkdir()
    p.write_bytes(b"".join(canonical_json_line(r) for r in raw))
    ledger = session / "gate1_ledger.jsonl"
    entry = {
        "episode_index": 4,
        "verdict": "HOLD",
        "sidecar_sha256": sha256_hex(p.read_bytes()),
        "session_id": "s-example",
    }
    if damage == "ledger_session":
        entry["session_id"] = "other"
    if damage == "ledger_raw":
        entry["sidecar_sha256"] = "0" * 64
    if damage == "legacy_session":
        del entry["session_id"]
    prior = entry | {"verdict": "PASS"}
    if damage in ("foreign_before_legacy", "matching_before_legacy", "foreign_other_episode"):
        prior["session_id"] = "s-example" if damage == "matching_before_legacy" else "other"
        if damage == "foreign_other_episode":
            prior["episode_index"] = 3
        del entry["session_id"]
    ledger.write_bytes(canonical_json_line(prior) + canonical_json_line(entry))
    m = dataset / "meta/episodes/chunk-000/file-003.parquet"
    d = dataset / "data/chunk-001/file-002.parquet"
    if parquet:
        pa = pytest.importorskip("pyarrow")
        import pyarrow.parquet as pq

        for path, rows in ((m, meta), (d, stored)):
            path.parent.mkdir(parents=True)
            table = pa.Table.from_pylist(rows)
            if path == d:
                for n in (ACTION, STATE):
                    vector_type = pa.list_(
                        pa.float64() if damage == "parquet_dtype" and n == ACTION else pa.float32()
                    )
                    table = table.set_column(
                        table.schema.get_field_index(n), n, table[n].cast(vector_type)
                    )
            pq.write_table(table, path)
    else:
        write(m, meta)
        write(d, stored)
    spec = {
        "schema_id": "kedalion.episode-label-inputs.v1",
        "session_id": "s-example",
        "episode_index": 4,
        "metadata_chunk": 0,
        "metadata_file": 3,
        "sha256": {
            name: sha256_hex(path.read_bytes())
            for name, path in (
                ("ledger", ledger),
                ("info", info_file),
                ("episode_metadata", m),
                ("data", d),
                ("sidecar", p),
                ("photometric_lock", dataset / "meta/photometric_lock.json"),
            )
        },
    }
    manifest = tmp / "inputs.json"
    write(manifest, spec)
    if damage == "tamper":
        d.write_bytes(d.read_bytes() + b" ")
    return [
        "--dataset-dir",
        str(dataset),
        "--session-dir",
        str(session),
        "--inputs",
        str(manifest),
        "--sha256",
        sha256_hex(manifest.read_bytes()),
    ]


def invoke(tmp, capsys, monkeypatch, damage=None, *, parquet=False, magnitudes=False):
    from kedalion.bringup import episode_labels as labels

    if not parquet:
        monkeypatch.setattr(
            labels,
            "_parquet_episode",
            lambda blob, columns, index: [
                {k: r[k] for k in columns} for r in json.loads(blob) if r["episode_index"] == index
            ],
        )
    args = plant(tmp, damage=damage, parquet=parquet)
    code = labels.main(args + (["--magnitudes"] if magnitudes else []))
    result = capsys.readouterr()
    return code, json.loads(result.out) if code == 0 else result.err


def assert_counts(report):
    assert report["gate1_verdict"] == "HOLD"
    assert report["raw_session_identity"] == "RECORDED_IN_LEDGER"
    assert report["frames"] == 4
    assert report["actions"]["frames"] == {"both": 1, "raw_only": 1, "sent_only": 1, "neither": 1}
    assert report["actions"]["by_joint"][KEYS[0]] == report["actions"]["frames"]
    assert report["actions"]["by_joint"][KEYS[-1]]["both"] == 4
    assert report["observations"]["matched_frames"] == 4
    assert report["data_shard"] == "data/chunk-001/file-002.parquet"
    assert report["training_consumption"] == "UNVERIFIED"


def test_recorded_float32_labels_have_four_separate_outcomes(tmp_path, capsys, monkeypatch):
    status, report = invoke(tmp_path, capsys, monkeypatch)
    assert status == 0
    assert_counts(report)


def test_state_divergence_report_does_not_hide_matching_actions(tmp_path, capsys, monkeypatch):
    status, r = invoke(tmp_path, capsys, monkeypatch, "state_mismatch")
    assert status == 0 and r["observations"]["matched_frames"] == 3
    assert r["observations"]["mismatch_by_joint"][KEYS[3]] == 1
    assert r["actions"]["frames"]["raw_only"] == 1


@pytest.mark.parametrize(
    "damage",
    [
        "missing_read_error",
        "reversed_read",
        "overlap",
        "meta_self",
        "ledger_session",
        "ledger_raw",
        "raw_index",
        "raw_phase",
        "uncaptured",
        "nonfinite",
        "bool_value",
        "stored_short",
        "frame_swap",
        "wrong_global",
        "bool_index",
        "duplicate_meta",
        "wrong_ref",
        "extent",
        "feature_names",
        "feature_dtype",
        "bad_version",
        "wrong_lock",
        "tamper",
    ],
)
def test_invalid_sources_produce_no_report(tmp_path, capsys, monkeypatch, damage):
    code, detail = invoke(tmp_path, capsys, monkeypatch, damage)
    assert code == 2 and "refused" in detail


def test_genuine_arrow_parquet_roundtrip(tmp_path, capsys, monkeypatch):
    code, data = invoke(tmp_path, capsys, monkeypatch, parquet=True)
    assert code == 0
    assert_counts(data)


def test_genuine_arrow_schema_must_store_float32(tmp_path, capsys, monkeypatch):
    code, detail = invoke(tmp_path, capsys, monkeypatch, "parquet_dtype", parquet=True)
    assert code == 2 and "float32" in detail


def test_historical_ledger_without_recorded_session_names_its_limit(tmp_path, capsys, monkeypatch):
    code, r = invoke(tmp_path, capsys, monkeypatch, "legacy_session")
    assert code == 0
    assert r["raw_session_identity"] == "LEGACY_SESSION_UNRECORDED"
    assert r["gate1_verdict"] == "HOLD"


@pytest.mark.parametrize("magnitudes", [False, True])
@pytest.mark.parametrize(
    "damage,reason",
    [
        ("foreign_before_legacy", "session"),
        ("foreign_other_episode", "session"),
        ("float32_overflow", "float32"),
    ],
)
def test_audit_refuses_conflicting_identity_or_quantization_overflow(
    tmp_path, capsys, monkeypatch, damage, reason, magnitudes
):
    code, detail = invoke(tmp_path, capsys, monkeypatch, damage, magnitudes=magnitudes)
    assert code == 2
    assert "refused" in detail and reason in detail


def test_consistent_earlier_identity_with_anonymous_amendment_preserves_legacy_scope(
    tmp_path, capsys, monkeypatch
):
    code, r = invoke(tmp_path, capsys, monkeypatch, "matching_before_legacy")
    assert code == 0 and r["raw_session_identity"] == "LEGACY_SESSION_UNRECORDED"


@pytest.mark.parametrize(
    "damage,digest",
    [
        (None, "fc53974dd1252a27683b492e04d21467c38608905bec6520625b7e5d5e055961"),
        ("legacy_session", "744a500cdddbfdea1829e9bfbea61b4b7e1d2ee4b06cf9add5979f77d2bc680c"),
    ],
)
def test_v1_report_reproduces_prior_canonical_bytes(tmp_path, capsys, monkeypatch, damage, digest):
    # Independent pins of the same original fixture run against commit b78e407.
    code, report = invoke(tmp_path, capsys, monkeypatch, damage)
    assert code == 0 and sha256_hex(canonical_json_line(report)) == digest


def test_optional_magnitudes_compare_named_label_and_proposal_with_the_return(
    tmp_path, capsys, monkeypatch
):
    from kedalion.bringup import episode_labels as labels

    def decoded(blob, columns, index):
        return [{k: r[k] for k in columns} for r in json.loads(blob) if r["episode_index"] == index]

    monkeypatch.setattr(labels, "_parquet_episode", decoded)
    args = plant(tmp_path)
    assert labels.main(args) == 0
    historical = json.loads(capsys.readouterr().out)
    assert "magnitudes" not in historical
    assert historical["schema_id"] == "kedalion.episode-label-report.v1"
    assert labels.main([*args, "--magnitudes"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["schema_id"] == "kedalion.episode-label-report.v2"
    assert historical["actions"] == report["actions"]
    gaps = report["magnitudes"]["by_joint"]
    assert set(gaps) == set(KEYS)
    motor = gaps[KEYS[0]]
    assert motor["unit"] == "degree" and motor["frames"] == 4
    raw = motor["proposed_minus_returned"]
    assert raw["nonzero_frames"] == 3
    assert raw["rms"] == pytest.approx((3 * 2.25**2 / 4) ** 0.5)
    assert raw["max_abs"] == pytest.approx(2.25)
    label = motor["stored_minus_returned"]
    assert label["nonzero_frames"] == 2
    assert label["rms"] == pytest.approx(((2.25**2 + 2.75**2) / 4) ** 0.5)
    assert label["max_abs"] == pytest.approx(2.75)
    assert label["first_peak_global_index"] == 20
    for k in KEYS[1:]:
        assert gaps[k]["unit"] == ("gripper_percent" if k.endswith("gripper.pos") else "degree")
        for grouping in ("proposed_minus_returned", "stored_minus_returned"):
            assert gaps[k][grouping] == {
                "nonzero_frames": 0,
                "rms": 0.0,
                "max_abs": 0.0,
                "first_peak_global_index": None,
            }
