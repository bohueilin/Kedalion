"""Compare the values stored in one LeRobot v3 episode with the writer's raw sidecar."""

from __future__ import annotations

import argparse
import math
import struct
import sys
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.bringup.admission import latest_ledger_entries
from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads
from kedalion.evidence.sidecar_bus import MOTOR_NAMES

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Index = Annotated[int, Field(ge=0)]
MOTORS = tuple(f"{side}_{m}.pos" for side in ("left", "right") for m in MOTOR_NAMES)
META = (
    "episode_index",
    "length",
    "meta/episodes/chunk_index",
    "meta/episodes/file_index",
    "data/chunk_index",
    "data/file_index",
    "dataset_from_index",
    "dataset_to_index",
)
DATA = ("episode_index", "frame_index", "index", "action", "observation.state")
DEFAULT_PATH = "data/chunk-{chunk_index:03d}/file-{file_index:03d}.parquet"
CATEGORIES = ("both", "raw_only", "sent_only", "neither")


class _Digests(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    ledger: Digest
    info: Digest
    episode_metadata: Digest
    data: Digest
    sidecar: Digest
    photometric_lock: Digest


class _Inputs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    schema_id: Literal["kedalion.episode-label-inputs.v1"]
    session_id: Annotated[str, Field(min_length=1)]
    episode_index: Index
    metadata_chunk: Index
    metadata_file: Index
    sha256: _Digests


def _pinned(root, name, digest):
    path = root
    for part in Path(name).parts:
        path = path / part
        if path.is_symlink():
            raise ValueError(f"redirected source: {name}")
    raw = path.read_bytes()
    if sha256_hex(raw) != digest:
        raise ValueError(f"digest mismatch: {name}")
    return raw


def _parquet_episode(raw, columns, index):
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise ValueError(
            "the installed LeRobot dataset environment needs pyarrow to read Parquet"
        ) from exc
    table = pq.read_table(
        pa.BufferReader(raw),
        columns=list(columns),
        filters=[("episode_index", "=", index)],
        use_threads=False,
    )
    for name in columns:
        kind = table.schema.field(name).type
        if name in ("action", "observation.state"):
            if not (
                (pa.types.is_list(kind) or pa.types.is_fixed_size_list(kind))
                and pa.types.is_float32(kind.value_type)
            ):
                raise ValueError(f"{name} needs a Parquet float32 vector")
        elif not pa.types.is_integer(kind):
            raise ValueError(f"{name} needs a Parquet integer")
    return table.to_pylist()


def _feature(info, key):
    feature = info["features"][key]
    names = feature["names"]
    if not (
        feature["dtype"] == "float32"
        and feature["shape"] == [len(MOTORS)]
        and isinstance(names, list)
        and len(names) == len(MOTORS)
        and set(names) == set(MOTORS)
    ):
        raise ValueError(f"unsupported {key} feature ordering, shape or dtype")
    return names


def _f32(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("motor value must be finite and numeric")
    try:
        converted = struct.unpack("f", struct.pack("f", value))[0]
    except OverflowError as exc:
        raise ValueError("motor value exceeds finite float32 range") from exc
    if not math.isfinite(converted):
        raise ValueError("motor value exceeds finite float32 range")
    return converted


def _category(raw, sent):
    if raw and sent:
        return "both"
    if raw:
        return "raw_only"
    return "sent_only" if sent else "neither"


def _stored(values, order):
    if not isinstance(values, list) or len(values) != len(order):
        raise ValueError("incomplete stored motor vector")
    if any(_f32(v) != v for v in values):
        raise ValueError("stored motor vector contains an unrepresentable float32")
    return dict(zip(order, values, strict=True))


def _compare(data, raw, info, index, first):
    action_order = _feature(info, "action")
    state_order = _feature(info, "observation.state")
    per_joint = {k: dict.fromkeys(CATEGORIES, 0) for k in MOTORS}
    frames = dict.fromkeys(CATEGORIES, 0)
    mismatch = dict.fromkeys(MOTORS, 0)
    matched = 0
    previous_end = -1
    for t, (stored, original) in enumerate(zip(data, raw, strict=True)):
        for source, field, expected in (
            (stored, "episode_index", index),
            (stored, "index", first + t),
            (stored, "frame_index", t),
            (original, "episode_index", index),
            (original, "tick", t),
        ):
            if type(source[field]) is not int or source[field] != expected:
                raise ValueError(f"frame {t}: source index differs from its recorded position")
        stamps = [
            original.get(k)
            for k in ("t_bus_read_start", "t_bus_read_end", "t_send_start", "t_send_end")
        ]
        if (
            original.get("phase") != "record"
            or original["read_error"] is not None
            or any(type(v) is not int or v < 0 for v in stamps)
            or stamps != sorted(stamps)
            or stamps[0] < previous_end
        ):
            raise ValueError(f"frame {t}: incomplete record-phase observation/write")
        previous_end = stamps[-1]
        for field in ("a_raw", "a_clamped", "q_follower"):
            if not isinstance(original[field], dict) or original[field].keys() != set(MOTORS):
                raise ValueError(f"frame {t}: incomplete twelve-motor {field}")
        action = _stored(stored["action"], action_order)
        state = _stored(stored["observation.state"], state_order)
        raw_matches = {k: action[k] == _f32(original["a_raw"][k]) for k in MOTORS}
        sent_matches = {k: action[k] == _f32(original["a_clamped"][k]) for k in MOTORS}
        state_matches = {k: state[k] == _f32(original["q_follower"][k]) for k in MOTORS}
        for k in MOTORS:
            per_joint[k][_category(raw_matches[k], sent_matches[k])] += 1
            mismatch[k] += not state_matches[k]
        frames[_category(all(raw_matches.values()), all(sent_matches.values()))] += 1
        matched += all(state_matches.values())
    return {
        "actions": {"frames": frames, "by_joint": per_joint},
        "observations": {"matched_frames": matched, "mismatch_by_joint": mismatch},
    }


def _gap_summary(differences, first):
    norm = peak = 0.0
    peak_index = None
    nonzero = count = 0
    for offset, gap in enumerate(differences):
        norm = math.hypot(norm, gap)
        count += 1
        nonzero += gap != 0
        if abs(gap) > peak:
            peak, peak_index = abs(gap), first + offset
    return {
        "nonzero_frames": nonzero,
        "rms": norm / math.sqrt(count),
        "max_abs": peak,
        "first_peak_global_index": peak_index,
    }


def _magnitudes(stored, raw, info, first):
    by_joint = {}
    for column, motor in enumerate(_feature(info, "action")):
        proposed_gaps = (_f32(t["a_raw"][motor]) - _f32(t["a_clamped"][motor]) for t in raw)
        stored_gaps = (
            frame["action"][column] - _f32(t["a_clamped"][motor])
            for frame, t in zip(stored, raw, strict=True)
        )
        by_joint[motor] = {
            "frames": len(raw),
            "unit": "gripper_percent" if motor.endswith("gripper.pos") else "degree",
            "proposed_minus_returned": _gap_summary(proposed_gaps, first),
            "stored_minus_returned": _gap_summary(stored_gaps, first),
        }
    return {"representation": "float32_action_coordinates", "by_joint": by_joint}


def audit(dataset_dir, session_dir, inputs, sha256, *, magnitudes=False):
    manifest = _pinned(inputs.parent, inputs.name, sha256)
    spec = _Inputs.model_validate(strict_json_loads(manifest))
    pins, index = spec.sha256, spec.episode_index
    if not spec.session_id.strip() or spec.session_id == "TBD-measure":
        raise ValueError("expected a recorded session ID")
    ledger_bytes = _pinned(session_dir, "gate1_ledger.jsonl", pins.ledger)
    latest = latest_ledger_entries(ledger_bytes)
    ledger_row = latest.get(index)
    if (
        not ledger_row
        or ledger_row.get("sidecar_sha256") != pins.sidecar
        or ledger_row.get("session_id", spec.session_id) != spec.session_id
    ):
        raise ValueError("the latest ledger entry does not bind the supplied sidecar and session")
    if "session_id" not in ledger_row:
        # The ledger validator checks all explicit identities agree with one
        # another. An anonymous latest amendment cannot bind them to this archive.
        for line in ledger_bytes.splitlines():
            if strict_json_loads(line).get("session_id", spec.session_id) != spec.session_id:
                raise ValueError("an earlier or other ledger entry names a different session")
    lock = _pinned(dataset_dir, "meta/photometric_lock.json", pins.photometric_lock)
    _pinned(session_dir, "photometric_lock.json", pins.photometric_lock)
    if strict_json_loads(lock)["session_id"] != spec.session_id:
        raise ValueError("session identity differs from the lock")
    info = strict_json_loads(_pinned(dataset_dir, "meta/info.json", pins.info))
    if info["codebase_version"] != "v3.0" or info["data_path"] != DEFAULT_PATH:
        raise ValueError("expected the LeRobot v3.0 data layout")
    ep_shard = (
        f"meta/episodes/chunk-{spec.metadata_chunk:03d}/file-{spec.metadata_file:03d}.parquet"
    )
    metadata = _parquet_episode(_pinned(dataset_dir, ep_shard, pins.episode_metadata), META, index)
    if len(metadata) != 1:
        raise ValueError("expected one episode in the supplied metadata shard")
    record = metadata[0]
    if (
        any(type(record[k]) is not int or record[k] < 0 for k in META)
        or record["meta/episodes/chunk_index"] != spec.metadata_chunk
        or record["meta/episodes/file_index"] != spec.metadata_file
        or record["episode_index"] != index
        or record["length"] == 0
        or record["dataset_to_index"] - record["dataset_from_index"] != record["length"]
    ):
        raise ValueError("inconsistent recorded episode extent or data location")
    data_path = DEFAULT_PATH.format(
        chunk_index=record["data/chunk_index"], file_index=record["data/file_index"]
    )
    stored = _parquet_episode(_pinned(dataset_dir, data_path, pins.data), DATA, index)
    raw = [
        strict_json_loads(line)
        for line in _pinned(
            session_dir, f"sidecar/episode_{index:06d}.jsonl", pins.sidecar
        ).splitlines()
    ]
    if len(stored) != record["length"] or len(raw) != len(stored):
        raise ValueError("episode metadata, data shard and raw sidecar counts differ")
    report = {
        "schema_id": "kedalion.episode-label-report.v1",
        "session_id": spec.session_id,
        "episode_index": index,
        "frames": len(raw),
        "metadata_shard": ep_shard,
        "data_shard": data_path,
        "dataset_from_index": record["dataset_from_index"],
        "dataset_to_index": record["dataset_to_index"],
        "inputs_sha256": sha256,
        "source_sha256": pins.model_dump(),
        "raw_session_identity": "RECORDED_IN_LEDGER"
        if "session_id" in ledger_row
        else "LEGACY_SESSION_UNRECORDED",
        "gate1_verdict": ledger_row["verdict"],
        "training_consumption": "UNVERIFIED",
        **_compare(stored, raw, info, index, record["dataset_from_index"]),
    }
    if magnitudes:
        report["schema_id"] = "kedalion.episode-label-report.v2"
        report["magnitudes"] = _magnitudes(stored, raw, info, record["dataset_from_index"])
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", required=True, type=Path)
    parser.add_argument("--session-dir", required=True, type=Path)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--magnitudes", action="store_true", help="report per-motor action gaps")
    args = parser.parse_args(argv)
    try:
        report = audit(**vars(args))
    except (OSError, KeyError, ValueError, TypeError, OverflowError, RecursionError) as exc:
        print(f"episode label audit refused: {exc}", file=sys.stderr)
        return 2
    sys.stdout.write(canonical_json_line(report).decode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
