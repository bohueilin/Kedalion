"""Compare archived selected-episode action/state means with the original binary32 motion rows."""

from __future__ import annotations

import argparse
import hashlib
import math
import os
import struct
import sys
from fractions import Fraction
from pathlib import Path

from kedalion.bringup import training_view as tv
from kedalion.bringup.episode_labels import DATA, META
from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads

# Every finite IEEE 754 binary32 is an integer multiple of the smallest subnormal, 2**-149.
UNIT = 1 << 149


def _reader(path, pin, columns, float_columns, *, original_frames):
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise ValueError(
            "use the locked dataset environment with PyArrow for motion replay"
        ) from exc
    src = tv._open(path)
    try:
        identity = tv._identity(os.fstat(src.fileno()))
        if hashlib.file_digest(src, "sha256").hexdigest() != pin:
            raise ValueError(f"Parquet bytes differ from the original source index: {path.name}")
        src.seek(0)
        table = pq.ParquetFile(src)
        types = {}
        for name in float_columns:
            typ = table.schema_arrow.field(name).type
            if not (
                pa.types.is_list(typ)
                or pa.types.is_fixed_size_list(typ)
                or pa.types.is_large_list(typ)
            ):
                raise ValueError(f"{name} lacks a retained vector dtype")
            if pa.types.is_float32(typ.value_type):
                types[name] = "float32"
            elif not original_frames and pa.types.is_float64(typ.value_type):
                types[name] = "float64"
            else:
                raise ValueError(f"unsupported {name} scalar dtype: {typ.value_type}")
    except BaseException:
        src.close()
        raise

    def rows():
        with src:
            for batch in table.iter_batches(columns=list(columns), use_threads=False):
                yield from batch.to_pylist()
            if identity != tv._identity(os.fstat(src.fileno())) or identity != tv._identity(
                tv._path(path).lstat()
            ):
                raise ValueError(f"Parquet source changed during replay: {path.name}")

    return types, rows()


def _word32(value):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError("frame coordinates must be finite float32 values")
    try:
        same = struct.unpack("!f", struct.pack("!f", value))[0] == value
    except OverflowError:
        same = False
    if not same:
        raise ValueError("frame value cannot be represented by the declared float32 dtype")
    numerator, denominator = value.as_integer_ratio()
    return numerator * (UNIT // denominator)


def _metadata(root, files, selected, widths, reader):
    expected = set(selected)
    episodes = {}
    columns = [f"stats/{f}/{k}" for f in widths for k in ("mean", "count")]
    means = [f"stats/{f}/mean" for f in widths]
    for name in sorted(
        n for n in files if n.startswith("meta/episodes/") and n.endswith(".parquet")
    ):
        types, rows = reader(
            root / name, files[name], [*META, *columns], means, original_frames=False
        )
        for row in rows:
            i = tv._index_field(row, "episode_index")
            if i not in expected:
                continue
            if i in episodes or tv._shard(tv.META_PATH, "meta/episodes", row) != name:
                raise ValueError("duplicate or misfiled selected original episode")
            shard = tv._shard(tv.DEFAULT_PATH, "data", row)
            first = tv._index_field(row, "dataset_from_index")
            stop = tv._index_field(row, "dataset_to_index")
            n = tv._index_field(row, "length")
            if not n or stop - first != n or shard not in files:
                raise ValueError("selected original frame interval or data shard unavailable")
            features = {}
            for f, w in widths.items():
                col = f"stats/{f}/mean"
                mean = row[col]
                count = row[f"stats/{f}/count"]
                if (
                    not isinstance(count, list)
                    or len(count) != 1
                    or type(count[0]) is not int
                    or count[0] != n
                    or not isinstance(mean, list)
                    or len(mean) != w
                    or not all(type(x) is float and math.isfinite(x) for x in mean)
                ):
                    raise ValueError(f"invalid {f} count/mean for episode {i}")
                features[f] = {"mean": mean, "dtype": types[col], "sum": [0] * w}
            episodes[i] = {
                "start": first,
                "stop": stop,
                "shard": shard,
                "features": features,
                "rows": 0,
            }
    if set(episodes) != expected:
        raise ValueError("selected original episode missing from retained metadata")
    return episodes


def replay(*, dataset_root, ledger, receipt, receipt_sha256, reader=_reader):
    root, ledger, receipt = map(tv._path, (dataset_root, ledger, receipt))
    view = tv.verify_view(root, ledger, receipt, receipt_sha256, require_dense=True)
    raw = tv._read(receipt)
    if sha256_hex(raw) != receipt_sha256:
        raise ValueError("training view receipt changed during replay")
    record = strict_json_loads(raw)
    files = record["source_files"]
    info = tv._document(root, tv.INFO, files)
    widths = tv._dense_widths(info["features"])
    names = {}
    for f, w in widths.items():
        labels = info["features"][f].get("names")
        if labels is None:
            labels = [None] * w
        elif (
            not isinstance(labels, list)
            or len(labels) != w
            or not all(isinstance(s, str) and s.strip() for s in labels)
            or len(set(labels)) != w
        ):
            raise ValueError(f"ambiguous {f} coordinate names")
        names[f] = labels
    selected = view["selected_episode_ids"]
    episodes = _metadata(root, files, selected, widths, reader)
    for shard in sorted({ep["shard"] for ep in episodes.values()}):
        _, rows = reader(root / shard, files[shard], DATA, widths, original_frames=True)
        for row in rows:
            i = tv._index_field(row, "episode_index")
            if i not in episodes:
                continue
            ep = episodes[i]
            j = ep["rows"]
            if (
                ep["shard"] != shard
                or tv._index_field(row, "frame_index") != j
                or tv._index_field(row, "index") != ep["start"] + j
                or ep["start"] + j >= ep["stop"]
            ):
                raise ValueError(f"original frame identity or order differs for episode {i}")
            for f, w in widths.items():
                vector = row[f]
                if not isinstance(vector, list) or len(vector) != w:
                    raise ValueError(f"incomplete original {f} frame")
                sums = ep["features"][f]["sum"]
                for k, x in enumerate(vector):
                    sums[k] += _word32(x)
            ep["rows"] += 1
    reports = []
    peak = 0.0
    for i in selected:
        ep = episodes[i]
        n = ep["rows"]
        if n != ep["stop"] - ep["start"]:
            raise ValueError(f"missing original rows for episode {i}")
        features = {}
        for f, stats in ep["features"].items():
            coordinates = []
            for k, (total, saved) in enumerate(zip(stats["sum"], stats["mean"], strict=True)):
                mean = Fraction(total, n * UNIT)
                delta = float(Fraction.from_float(saved) - mean)
                peak = max(peak, abs(delta))
                coordinates.append(
                    {
                        "coordinate": k,
                        "name": names[f][k],
                        "archived_mean": saved,
                        "recomputed_mean": float(mean),
                        "archived_minus_recomputed": delta,
                    }
                )
            features[f] = {
                "n_frames": n,
                "frame_scalar_dtype": "float32",
                "archived_scalar_dtype": stats["dtype"],
                "coordinates": coordinates,
            }
        reports.append(
            {
                "episode_index": i,
                "original_frame_interval": [ep["start"], ep["stop"]],
                "data_shard_sha256": files[ep["shard"]],
                "features": features,
            }
        )
    if sha256_hex(tv._read(ledger)) != record["ledger_sha256"] or tv._session(root, ledger) != (
        record["session_id"],
        record["photometric_lock_sha256"],
    ):
        raise ValueError("ledger or session lock changed during motion mean replay")
    return {
        "schema_id": "kedalion.motion-mean-replay.v1",
        "method": "exact-binary32-sum-and-rational-subtraction.v1",
        "training_view": view,
        "ledger_sha256": record["ledger_sha256"],
        "session_id": record["session_id"],
        "selected_episode_ids": selected,
        "frame_count": sum(ep["rows"] for ep in episodes.values()),
        "coordinate_comparisons": len(selected) * sum(widths.values()),
        "max_abs_discrepancy": peak,
        "episodes": reports,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("dataset-root", "ledger", "receipt"):
        p.add_argument("--" + key, type=Path, required=True)
    p.add_argument("--receipt-sha256", required=True)
    try:
        print(canonical_json_line(replay(**vars(p.parse_args(argv)))).decode().rstrip())
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f"Motion mean replay refused: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
