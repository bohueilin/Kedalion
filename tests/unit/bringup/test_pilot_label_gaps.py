"""Replay the genuine Task 7.39 writer and verify the pilot's original action data."""

import json
import math

import pytest

from kedalion.bringup import episode_labels, pilot_freeze
from kedalion.bringup.gate1_sidecar import episode_meta, gate1_ticks
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.gates.episode_qa import write_sidecar
from tests.unit.bringup.test_gate1_sidecar import meta_fields, record
from tests.unit.bringup.test_pilot_freeze import root as root


def put(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical_json_line(obj))
    return sha256_hex(path.read_bytes())


def digest(path):
    return sha256_hex(path.read_bytes())


@pytest.fixture
def prepared(root, fake_bimanual, step_clock):
    session, dataset, sources = root / "session", root / "dataset", root / "sources"
    base, robot = record(root, fake_bimanual, step_clock)
    names = list(episode_labels.MOTORS)
    session_id = "s-pilot"
    lock = {"session_id": session_id}
    photo = put(session / "photometric_lock.json", lock)
    put(dataset / "meta/photometric_lock.json", lock)
    feature = {"dtype": "float32", "names": names, "shape": [12]}
    info = put(
        dataset / "meta/info.json",
        {
            "codebase_version": "v3.0",
            "data_path": episode_labels.DEFAULT_PATH,
            "features": {"action": feature, "observation.state": feature},
        },
    )
    review, ledger, meta_rows, data_rows = {}, [], [], []
    for i in range(11):
        n = 2 if i == 1 else 4
        rows = []
        start = len(data_rows)
        for t, original in enumerate(base[:n]):
            q = dict.fromkeys(names, 0.0)
            raw = q | {names[0]: 4.0 if i == 1 else 1.0}
            row = original | dict(episode_index=i, tick=t, q_follower=q, a_raw=raw, a_clamped=q)
            rows.append(row)
            data_rows.append(
                dict(
                    episode_index=i,
                    frame_index=t,
                    index=start + t,
                    action=list(raw.values()),
                    **{"observation.state": list(q.values())},
                )
            )
        p = session / "sidecar" / f"episode_{i:06d}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"".join(map(canonical_json_line, rows)))
        ledger.append(
            {
                "episode_index": i,
                "session_id": session_id,
                "verdict": "PASS",
                "sidecar_sha256": digest(p),
            }
        )
        meta = episode_meta(rows, **meta_fields(robot, episode_index=i, session_id=session_id))
        write_sidecar(
            session / "gate1" / f"episode_{i:06d}",
            gate1_ticks(rows, meta.fps, sorted(meta.cameras)),
            meta,
        )
        meta_rows.append(
            dict(zip(episode_labels.META, (i, n, 0, 0, 0, 0, start, start + n), strict=True))
        )
        review[str(i)] = "reject" if i == 10 else "keep"
    ledger.append(ledger[1] | {"verdict": "HOLD"})
    ledger_path = session / "gate1_ledger.jsonl"
    ledger_path.write_bytes(b"".join(map(canonical_json_line, ledger)))
    put(root / "review.json", review)
    pilot_freeze.measure(root, session, root / "review.json", root / "pilot", "test-pilot")
    shared = {"info": info, "ledger": digest(ledger_path), "photometric_lock": photo}
    meta_path = dataset / "meta/episodes/chunk-000/file-000.parquet"
    data_path = dataset / "data/chunk-000/file-000.parquet"

    def build(native=False):
        if native:
            pa = pytest.importorskip("pyarrow")
            import pyarrow.parquet as pq

            for path, records in [(meta_path, meta_rows), (data_path, data_rows)]:
                path.parent.mkdir(parents=True, exist_ok=True)
                table = pa.Table.from_pylist(records)
                if path == data_path:
                    for f in ("action", "observation.state"):
                        table = table.set_column(
                            table.schema.get_field_index(f),
                            f,
                            table[f].cast(pa.list_(pa.float32())),
                        )
                pq.write_table(table, path)
        else:
            put(meta_path, meta_rows)
            put(data_path, data_rows)
        pins = {}
        for i in range(10):
            pins[str(i)] = put(
                sources / f"episode_{i:06d}.inputs.json",
                {
                    "schema_id": "kedalion.episode-label-inputs.v1",
                    "session_id": session_id,
                    "episode_index": i,
                    "metadata_chunk": 0,
                    "metadata_file": 0,
                    "sha256": shared
                    | {
                        "sidecar": ledger[i]["sidecar_sha256"],
                        "episode_metadata": digest(meta_path),
                        "data": digest(data_path),
                    },
                },
            )
        manifest = {
            "schema_id": "kedalion.pilot-label-gap-inputs.v1",
            "session_id": session_id,
            "pilot_sha256sums": digest(root / "pilot/SHA256SUMS"),
            "ledger_sha256": digest(ledger_path),
            "episode_manifests": pins,
        }
        return sources / "inputs.json", manifest

    return build


def run(root, p, m, monkeypatch, native=False):
    from kedalion.bringup.pilot_label_gaps import report

    if not native:
        monkeypatch.setattr(
            episode_labels,
            "_parquet_episode",
            lambda raw, cols, i: [
                {k: x[k] for k in cols} for x in json.loads(raw) if x["episode_index"] == i
            ],
        )
    return report(
        root=root,
        session_dir=root / "session",
        dataset_dir=root / "dataset",
        pilot_evidence=root / "pilot",
        inputs=p,
        sha256=put(p, m),
    )


@pytest.mark.parametrize("native", [False, True])
def test_pool_original_frames_with_withdrawal(root, prepared, monkeypatch, native):
    p, m = prepared(native)
    out = run(root, p, m, monkeypatch, native)
    assert out["review_kept"]["frames"] == 38
    assert out["kept_latest_pass"]["frames"] == 36
    assert out["withdrawn_pass_ids"] == [1]
    assert out["review_kept"]["episode_ids"] == list(range(10))
    motor = episode_labels.MOTORS[0]
    for category in ("proposed_minus_returned", "stored_minus_returned"):
        item = out["review_kept"]["by_joint"][motor][category]
        assert item["rms"] == pytest.approx(math.sqrt((36 + 2 * 16) / 38))
        assert item["nonzero_frames"] == 38
        assert item["peak"] == {"max_abs": 4.0, "episode_index": 1, "global_index": 4}
        assert out["kept_latest_pass"]["by_joint"][motor][category]["rms"] == pytest.approx(1.0)
    assert out["review_kept"]["by_joint"][episode_labels.MOTORS[-1]]["unit"] == "gripper_percent"


@pytest.mark.parametrize(
    "damage",
    ["missing", "extra", "pilot", "ledger", "foreign", "swap", "shard", "sidecar", "join", "pin"],
)
def test_refuses_unbound_or_incomplete_selection(root, prepared, monkeypatch, damage):
    p, m = prepared()
    if damage == "missing":
        del m["episode_manifests"]["1"]
    elif damage == "extra":
        m["episode_manifests"]["10"] = "a" * 64
    elif damage in ("pilot", "ledger"):
        m["pilot_sha256sums" if damage == "pilot" else "ledger_sha256"] = "0" * 64
    elif damage == "foreign":
        m["session_id"] = "other"
    elif damage == "swap":
        a, b = [p.parent / f"episode_{i:06d}.inputs.json" for i in [0, 1]]
        a.write_bytes(b.read_bytes())
        m["episode_manifests"]["0"] = digest(a)
    elif damage == "pin":
        m["episode_manifests"]["0"] = "a" * 64
    elif damage == "shard":
        (root / "dataset/data/chunk-000/file-000.parquet").unlink()
    elif damage == "sidecar":
        (root / "session/sidecar/episode_000001.jsonl").write_bytes(b"{}\n")
    elif damage == "join":
        (root / "session/gate1/episode_000001/meta.json").write_bytes(b"{}\n")
    with pytest.raises((ValueError, OSError)):
        run(root, p, m, monkeypatch)


def test_duplicate_original_manifest_member_is_refused_before_source_access(root, prepared):
    from kedalion.bringup.pilot_label_gaps import report

    path, spec = prepared()
    raw = canonical_json_line(spec).replace(
        b'"episode_manifests":{', b'"episode_manifests":{"0":"x",'
    )
    path.write_bytes(raw)
    with pytest.raises(ValueError, match="duplicate"):
        report(
            root=root,
            session_dir=root / "session",
            dataset_dir=root / "dataset",
            pilot_evidence=root / "pilot",
            inputs=path,
            sha256=sha256_hex(raw),
        )


def test_empty_admitted_subset_and_kept_never_admitted(root, prepared, monkeypatch):
    path, spec = prepared()
    ledger = root / "session/gate1_ledger.jsonl"
    rows = [json.loads(x) for x in ledger.read_bytes().splitlines()]
    rows[0]["verdict"] = "HOLD"
    rows.extend([r | {"verdict": "HOLD"} for r in rows[2:10]])
    ledger.write_bytes(b"".join(map(canonical_json_line, rows)))
    spec["ledger_sha256"] = digest(ledger)
    for k in spec["episode_manifests"]:
        p = path.parent / f"episode_{int(k):06d}.inputs.json"
        m = json.loads(p.read_bytes())
        m["sha256"]["ledger"] = spec["ledger_sha256"]
        spec["episode_manifests"][k] = put(p, m)
    out = run(root, path, spec, monkeypatch)
    assert out["kept_latest_pass"] == {"episode_ids": [], "frames": 0, "by_joint": {}}
    assert out["kept_without_recorded_pass_ids"] == [0]
    assert out["withdrawn_pass_ids"] == list(range(1, 10))
