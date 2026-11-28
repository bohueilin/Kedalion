"""Independently reconcile generated native row identities and model-space targets in Arrow."""

from __future__ import annotations

import argparse
import io
import math
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

import numpy as np

from kedalion.bringup.stage_a_lineage import _document
from kedalion.bringup.training_view import _path, _read
from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex, strict_json_loads
from kedalion.evidence.sidecar_bus import MOTOR_NAMES

NAMES = [f"{arm}_{joint}.pos" for arm in ("left", "right") for joint in MOTOR_NAMES]
VECTORS = ("observation.state", "action", "simulation.proposed_action")
SOURCE_IDS = ("source_episode", "source_frame", "group", "direction")
DATA_COLUMNS = [
    "index",
    "episode_index",
    "frame_index",
    "timestamp",
    "task_index",
    *VECTORS,
    *["simulation." + key for key in SOURCE_IDS],
]
META_COLUMNS = [
    "episode_index",
    "length",
    "dataset_from_index",
    "dataset_to_index",
    "data/chunk_index",
    "data/file_index",
]


def _check(ok, msg):
    if not ok:
        raise ValueError(msg)


def _parquet_rows(raw, columns, *, frames):
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise ValueError(
            "use the locked dataset environment for independent Arrow read-back"
        ) from exc
    file = pq.ParquetFile(io.BytesIO(raw))
    _check(set(columns).issubset(file.schema_arrow.names), "missing native Parquet column")
    for key in columns:
        typ = file.schema_arrow.field(key).type
        if frames and key in VECTORS:
            ok = (
                pa.types.is_list(typ) or pa.types.is_fixed_size_list(typ)
            ) and pa.types.is_float32(typ.value_type)
        elif frames and key == "timestamp":
            ok = pa.types.is_float32(typ)
        elif not frames and key == "task":
            ok = pa.types.is_string(typ) or pa.types.is_large_string(typ)
        else:
            ok = pa.types.is_int64(typ)
        _check(ok, f"wrong Arrow type for {key}: {typ}")
    return [
        r
        for batch in file.iter_batches(columns=columns, use_threads=False)
        for r in batch.to_pylist()
    ]


def _archive(plan, pin, source_dir, protocol, model_xml, edition, receipt_sha256):
    p = _document(plan, pin)
    r = _document(edition / "export.json", receipt_sha256)
    _check(
        p.get("schema_id") == "kedalion.synthetic-relative-export.v1"
        and r.get("schema_id") == "kedalion.synthetic-relative-dataset.v1"
        and p.get("scope") == r.get("scope") == "SIMULATION_ONLY"
        and r.get("plan_sha256") == pin
        and all(
            k in p and canonical_json_bytes(p[k]) == canonical_json_bytes(r.get(k))
            for k in (
                "session_id",
                "export_fps",
                "domain",
                "source_receipt_sha256",
                "source_npz_sha256",
                "protocol_sha256",
                "model_xml_sha256",
            )
        ),
        "native edition and generated plan disagree",
    )
    s = _document(source_dir / "source.json", p["source_receipt_sha256"])
    proto = _document(protocol, p["protocol_sha256"])
    _check(
        s.get("scope") == proto.get("scope") == p["scope"]
        and s.get("archive_sha256") == p["source_npz_sha256"]
        and s.get("protocol_sha256") == p["protocol_sha256"]
        and s["model_files"].get("so101.xml") == p["model_xml_sha256"]
        and type(p.get("seed_base")) is int
        and f"PCG64({p['seed_base']}+g)" in proto["population"],
        "inconsistent original source, generating protocol, seed or model",
    )
    blob = _read(model_xml)
    _check(sha256_hex(blob) == p["model_xml_sha256"], "original model XML hash differs")
    try:
        xml = ET.fromstring(blob)
    except ET.ParseError as exc:
        raise ValueError("invalid original model XML") from exc
    _check(
        xml.find("compiler") is not None and xml.find("compiler").get("angle") == "radian",
        "unsupported model angle units",
    )
    limits = []
    for joint in MOTOR_NAMES:
        nodes = xml.findall(f".//worldbody//joint[@name='{joint}']")
        _check(len(nodes) == 1 and nodes[0].get("type") == "hinge", "invalid original hinge")
        low, high = map(float, nodes[0].attrib["range"].split())
        _check(math.isfinite(low) and math.isfinite(high) and low < high, "invalid model range")
        limits.append([low, high])
    _check(
        r.get("motor_order") == NAMES
        and r.get("model_hinge_ranges_rad") == dict(zip(MOTOR_NAMES, limits, strict=True)),
        "recorded model coordinate definitions differ from original XML",
    )
    raw = _read(source_dir / "generated.npz")
    _check(sha256_hex(raw) == p["source_npz_sha256"], "original source archive differs")
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        needed = (
            "group",
            "direction",
            "train_mask",
            "paired",
            "applied",
            "proposed",
            "right_after",
            "clipped",
        )
        _check(set(needed).issubset(archive.files), "missing original trajectory data")
        arrays = {k: archive[k] for k in needed}
    _check(
        arrays["paired"].ndim == 3
        and arrays["paired"].shape[2] == 12
        and arrays["paired"].shape[1]
        == s.get("ticks_per_episode")
        == r.get("source_ticks_per_episode"),
        "inconsistent source horizon",
    )
    return p, r, arrays, limits


def _pinned(folder, name, pins):
    _check(name in pins, "unbound native member")
    blob = _read(folder / name)
    _check(sha256_hex(blob) == pins[name], f"native member changed: {name}")
    return blob


def _shards(folder, pins, prefix):
    expected = sorted(k for k in pins if k.startswith(prefix + "/") and k.endswith(".parquet"))
    actual = sorted(
        p.relative_to(folder).as_posix() for p in _path(folder / prefix).rglob("*.parquet")
    )
    _check(expected and expected == actual, "missing or additional native Parquet shards")
    return expected


def _f32(value):
    _check(type(value) in (int, float) and math.isfinite(value), "invalid numeric coordinate")
    return struct.pack("<f", value)


def _vectors(row, ep, t, arrays, limits, maxima):
    current = arrays["paired"][ep, t, :6]
    adjacent = arrays["paired"][ep, t + 1, :6]
    next_right = arrays["right_after"][ep, t]
    _check(
        np.array_equal(adjacent[3:], next_right)
        and np.array_equal(current[3:] + arrays["applied"][ep, t], next_right),
        "source response differs at next anchor",
    )
    proposed = current[3:] + arrays["proposed"][ep, t]
    dstates = (current[:3], adjacent[:3], adjacent[:3])
    rstates = (current[3:], next_right, proposed)
    for key, left, right in zip(VECTORS, dstates, rstates, strict=True):
        vector = row[key]
        _check(isinstance(vector, list) and len(vector) == 12, f"invalid {key} vector length")
        for i, (joint, stored) in enumerate(zip(NAMES, vector, strict=True)):
            axis = i % 6
            lo, hi = limits[axis]
            rad = float((left if i < 6 else right)[axis]) if axis < 3 else (lo + hi) / 2
            expected = math.degrees(rad) if axis < 5 else 100 * (rad - lo) / (hi - lo)
            _check(
                _f32(stored) == _f32(expected),
                f"{key} differs at source episode {ep}, frame {t}, joint {joint}",
            )
            recovered = math.radians(stored) if axis < 5 else lo + (hi - lo) * (stored / 100)
            maxima[key][joint] = max(maxima[key][joint], abs(recovered - rad))


def _part(folder, part, r, p, arrays, limits):
    summary = r["partitions"][part]
    _check(
        summary["repo_id"] == f"local-fixture/{p['session_id']}-{part.replace('_', '-')}",
        "partition repository ID disagrees",
    )
    pins = summary["files"]
    for name in pins:
        rel = PurePosixPath(name)
        _check(
            rel.parts and not rel.is_absolute() and ".." not in rel.parts and str(rel) == name,
            "invalid edition member name",
        )
    info = strict_json_loads(_pinned(folder, "meta/info.json", pins))
    stats = strict_json_loads(_pinned(folder, "meta/stats.json", pins))
    _check(
        info.get("robot_type") == "synthetic_so101_relative_model"
        and info["fps"] == p["export_fps"],
        "robot type or synthetic timebase disagrees",
    )
    for k in VECTORS:
        _check(
            info["features"].get(k) == {"dtype": "float32", "shape": [12], "names": NAMES},
            "vector feature order or types differ",
        )
    for k in SOURCE_IDS:
        _check(
            info["features"].get("simulation." + k)
            == {"dtype": "int64", "shape": [1], "names": [k]},
            "source ID feature differs",
        )
    groups = p["groups"][part]
    episodes = np.flatnonzero(np.isin(arrays["group"], groups)).tolist()
    _check(
        isinstance(groups, list)
        and groups
        and all(type(g) is int and g >= 0 for g in groups)
        and len(set(groups)) == len(groups)
        and len(episodes) == 2 * len(groups)
        and all(bool(arrays["train_mask"][i]) == (part == "train") for i in episodes),
        "invalid original split membership",
    )
    for g in groups:
        _check(
            sorted(int(arrays["direction"][i]) for i in episodes if arrays["group"][i] == g)
            == [-1, 1],
            "incomplete original signed twin group",
        )
    transitions = arrays["paired"].shape[1] - 1
    total = len(episodes) * transitions
    _check(
        info["total_frames"] == summary["frames"] == total
        and info["total_episodes"] == len(episodes) == len(summary["episodes"]),
        "native population or endpoint count disagrees",
    )
    for k in VECTORS:
        _check(
            stats.get(k, {}).get("count") == [total],
            f"partition-native statistics count differs for {k}",
        )
    data_shards = _shards(folder, pins, "data")
    meta_shards = _shards(folder, pins, "meta/episodes")
    tasks = _parquet_rows(
        _pinned(folder, "meta/tasks.parquet", pins), ["task_index", "task"], frames=False
    )
    _check(
        len(tasks) == 1
        and type(tasks[0].get("task_index")) is int
        and tasks[0]["task_index"] == 0
        and tasks[0].get("task")
        == "Maintain the initial relative gripperframe displacement in the generated model.",
        "native task caption or index disagrees with the generated objective",
    )
    used = {"meta/tasks.parquet", "meta/info.json", "meta/stats.json", *data_shards, *meta_shards}
    for name in pins.keys() - used:
        _pinned(folder, name, pins)
    data = {}
    for name in data_shards:
        for row in _parquet_rows(_pinned(folder, name, pins), DATA_COLUMNS, frames=True):
            i = row["index"]
            _check(type(i) is int and i not in data, "invalid or duplicate native global index")
            _check(i == len(data), "native frame storage order disagrees with global index")
            data[i] = (name, row)
    _check(
        len(data) == total and min(data) == 0 and max(data) == total - 1,
        "missing or extra native frame",
    )
    meta = {}
    for name in meta_shards:
        for row in _parquet_rows(_pinned(folder, name, pins), META_COLUMNS, frames=False):
            i = row["episode_index"]
            _check(type(i) is int and i not in meta, "duplicate native episode metadata")
            _check(i == len(meta), "native episode metadata storage order disagrees with index")
            meta[i] = row
    _check(set(meta) == set(range(len(episodes))), "missing native episode metadata")
    maxima = {k: dict.fromkeys(NAMES, 0.0) for k in VECTORS}
    clips = distinct = 0
    for native, ep in enumerate(episodes):
        begin = native * transitions
        group, direction = int(arrays["group"][ep]), int(arrays["direction"][ep])
        expected = {
            "native_episode": native,
            "source_episode": ep,
            "group": group,
            "direction": direction,
            "group_seed": p["seed_base"] + group,
            "source_endpoint_frame": transitions,
            "native_global_from": begin,
            "native_global_to": begin + transitions,
        }
        _check(
            canonical_json_bytes(expected) == canonical_json_bytes(summary["episodes"][native]),
            "source episode lineage disagrees",
        )
        m = meta[native]
        _check(
            m["length"] == transitions
            and m["dataset_from_index"] == begin
            and m["dataset_to_index"] == begin + transitions,
            "native episode boundaries differ",
        )
        name = f"data/chunk-{m['data/chunk_index']:03d}/file-{m['data/file_index']:03d}.parquet"
        for tick in range(transitions):
            found, row = data[begin + tick]
            source = {
                "source_episode": ep,
                "source_frame": tick,
                "group": group,
                "direction": direction,
            }
            wanted = {
                "index": begin + tick,
                "frame_index": tick,
                "episode_index": native,
                "task_index": 0,
            } | {"simulation." + k: v for k, v in source.items()}
            _check(
                found == name
                and all(type(row[k]) is int and row[k] == v for k, v in wanted.items()),
                "native frame or original episode/tick pointer differs",
            )
            _check(
                _f32(row["timestamp"]) == _f32(tick / p["export_fps"]),
                "synthetic native timestamp differs",
            )
            _vectors(row, ep, tick, arrays, limits, maxima)
            clips += int(np.any(arrays["clipped"][ep, tick]))
            distinct += int(row["action"] != row["simulation.proposed_action"])
    return {
        "native_episodes": len(episodes),
        "native_frames": total,
        "native_stats_file_sha256": pins["meta/stats.json"],
        "native_stats_canonical_sha256": sha256_hex(canonical_json_bytes(stats)),
        "source_episodes": episodes,
        "original_groups": groups,
        "source_clipped_frames": clips,
        "distinct_native_proposal_frames": distinct,
        "inverse_max_abs_error_rad": maxima,
        "exact_float32_comparisons": total * len(VECTORS) * len(NAMES),
    }


def audit_edition(plan, plan_sha256, source_dir, protocol, model_xml, edition, receipt_sha256):
    """Read both local native roots against original sources and an independent edition pin."""
    p, r, arrays, limits = _archive(
        plan, plan_sha256, source_dir, protocol, model_xml, edition, receipt_sha256
    )
    _check(
        set(r["partitions"]) == set(p["groups"]) == {"train", "held_out"}
        and not set(p["groups"]["train"]) & set(p["groups"]["held_out"]),
        "overlapping or missing partition",
    )
    parts = {
        part: _part(edition / part, part, r, p, arrays, limits) for part in ("train", "held_out")
    }
    return {
        "schema_id": "kedalion.synthetic-relative-readback.v1",
        "scope": p["scope"],
        "session_id": p["session_id"],
        "plan_sha256": plan_sha256,
        "edition_receipt_sha256": receipt_sha256,
        "source_npz_sha256": p["source_npz_sha256"],
        "model_xml_sha256": p["model_xml_sha256"],
        "model_coordinates": NAMES,
        "partitions": parts,
        "total_native_frames": sum(v["native_frames"] for v in parts.values()),
        "exact_float32_comparisons": sum(v["exact_float32_comparisons"] for v in parts.values()),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("plan", "source-dir", "protocol", "model-xml", "edition"):
        parser.add_argument("--" + flag, type=Path, required=True)
    for flag in ("plan-sha256", "receipt-sha256"):
        parser.add_argument("--" + flag, required=True)
    try:
        result = audit_edition(**vars(parser.parse_args(argv)))
        print(canonical_json_bytes(result).decode())
        return 0
    except (ValueError, KeyError, TypeError, OSError, OverflowError) as error:
        print(f"generated dataset read-back refused: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
