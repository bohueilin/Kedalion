"""Prepare a private LeRobot v3 dataset root whose statistics cover the selected episodes."""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import math
import os
import re
import shutil
import stat
import sys
import tempfile
from pathlib import Path

from kedalion.bringup.admission import latest_ledger_entries
from kedalion.bringup.episode_labels import DEFAULT_PATH
from kedalion.evidence.canonical import (
    canonical_digest,
    canonical_json_line,
    sha256_hex,
    strict_json_loads,
)

VIDEO_PATH = "videos/{video_key}/chunk-{chunk_index:03d}/file-{file_index:03d}.mp4"
META_PATH = "meta/episodes/chunk-{chunk_index:03d}/file-{file_index:03d}.parquet"
STATS = "meta/stats.json"
INFO = "meta/info.json"
LEGACY = "kedalion.selected-training-view.v1"
SCHEMA = "kedalion.selected-training-view.v2"
DENSE = ("action", "observation.state")
DENSE_VALIDATION = "selected-action-state-counts-and-finite-frame-vectors.v1"
AGGREGATION = "lerobot-0.6.1-aggregate_stats-in-original-episode-order"
LOCK = "meta/photometric_lock.json"


def _path(path):
    path = Path(path).absolute()
    if ".." in path.parts or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError(f"redirected training view source or output: {path.name}")
    return path


def _open(path):
    path = _path(path)
    flags = os.O_RDONLY | os.O_NONBLOCK
    if sys.platform == "darwin":
        # macOS sys/fcntl.h O_NOFOLLOW_ANY covers every component in the same lookup.
        fd = os.open(path, flags | 0x20000000)
    else:
        directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        parent = os.open(path.anchor, directory_flags)
        try:
            for name in path.parts[1:-1]:
                child = os.open(name, directory_flags, dir_fd=parent)
                os.close(parent)
                parent = child
            fd = os.open(path.name, flags | os.O_NOFOLLOW, dir_fd=parent)
        finally:
            os.close(parent)
    handle = os.fdopen(fd, "rb")
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        handle.close()
        raise ValueError(f"expected a regular file: {path.name}")
    return handle


def _read(path):
    with _open(path) as source:
        return source.read()


def _identity(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def _inventory(root):
    if not _path(root).is_dir():
        raise ValueError("missing closed dataset root")
    files = {}
    identities = {}
    for folder, dirs, names in os.walk(root, onerror=_raise_walk_error):
        folder = Path(folder)
        identities[folder] = _identity(_path(folder).lstat())
        for d in dirs:
            _path(folder / d)
        # The Hub's local download receipt/cache does not supply any v3 frame or statistic.
        if folder == root and ".cache" in dirs:
            dirs.remove(".cache")
        for name in names:
            path = folder / name
            with _open(path) as src:
                identities[path] = _identity(os.fstat(src.fileno()))
                sha = hashlib.file_digest(src, "sha256").hexdigest()
            files[path.relative_to(root).as_posix()] = sha
    if any(_identity(_path(p).lstat()) != identity for p, identity in identities.items()):
        raise ValueError("closed dataset changed during read-back")
    if not {STATS, INFO, "meta/tasks.parquet"} <= files.keys():
        raise ValueError("incomplete LeRobot v3 dataset")
    return files


def _raise_walk_error(exc):
    raise exc


def _document(root, name, files):
    data = _read(root / name)
    if sha256_hex(data) != files[name]:
        raise ValueError(f"{name} changed since inventory")
    obj = strict_json_loads(data)
    if not isinstance(obj, dict):
        raise ValueError(f"invalid object in {name}")
    return obj


def _session(root, ledger):
    a = _read(root / LOCK)
    b = _read(ledger.with_name("photometric_lock.json"))
    if a != b:
        raise ValueError("dataset and ledger photometric lock bytes differ")
    lock = strict_json_loads(a)
    identity = lock.get("session_id") if isinstance(lock, dict) else None
    if not isinstance(identity, str) or not identity.strip() or identity == "TBD-measure":
        raise ValueError("photometric lock must identify the collection session")
    return identity, sha256_hex(a)


def _selection(ledger_bytes, n, session_id):
    records = latest_ledger_entries(ledger_bytes)
    if type(n) is not int or n <= 0 or set(records) != set(range(n)):
        raise ValueError("latest ledger entries must cover every original dataset episode")
    if any(row.get("session_id") != session_id for row in records.values()):
        raise ValueError("latest ledger entries must identify the dataset's photometric session")
    selected = sorted(i for i, row in records.items() if row["verdict"] == "PASS")
    if not selected:
        raise ValueError("no latest PASS episodes")
    return selected


def _parquet_rows(path, columns):
    try:
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise ValueError("prepare requires the locked LeRobot Parquet environment") from exc
    with _open(path) as src:
        data = pq.ParquetFile(src)
        for batch in data.iter_batches(columns=columns, use_threads=False):
            yield from batch.to_pylist()


def _native_aggregate(episodes):
    # Receipt verification is independent of LeRobot. Only preparation opens the
    # optional adapter that knows the pinned writer's estimator.
    from kedalion.lerobot_adapters.training_stats import aggregate_episode_stats

    return aggregate_episode_stats(episodes)


def _index_field(row, name):
    v = row[name]
    if type(v) is not int or v < 0:
        raise ValueError(f"invalid original {name}")
    return v


def _shard(template, group, row, video_key=None):
    return template.format(
        chunk_index=_index_field(row, f"{group}/chunk_index"),
        file_index=_index_field(row, f"{group}/file_index"),
        video_key=video_key,
    )


def _dense_widths(features):
    widths = {}
    for name in DENSE:
        feature = features.get(name, {})
        shape = feature.get("shape")
        if (
            feature.get("dtype") != "float32"
            or not isinstance(shape, list)
            or len(shape) != 1
            or type(shape[0]) is not int
            or shape[0] <= 0
        ):
            raise ValueError(f"{name} must declare a dense float32 vector feature")
        widths[name] = shape[0]
    return widths


def _check_frames(root, by_shard, selected, widths):
    selected = set(selected)
    keys = ("episode_index", "frame_index", "index")
    for shard, intervals in by_shard.items():
        expected = ((i, j, first + j) for i, first, length in intervals for j in range(length))
        rows = _parquet_rows(root / shard, [*keys, *widths])
        for row, identity in zip(rows, expected, strict=True):
            if tuple(_index_field(row, k) for k in keys) != identity:
                raise ValueError("frame membership or original index differs from episode metadata")
            if identity[0] not in selected:
                continue
            for name, width in widths.items():
                vector = row.get(name)
                if (
                    not isinstance(vector, list)
                    or len(vector) != width
                    or not all(type(x) in (float, int) and math.isfinite(x) for x in vector)
                ):
                    raise ValueError(f"original frame {identity[2]} lacks its finite {name} vector")


def _derive(root, files, info, original_stats, selected):
    if "meta/interrupted-save.json" in files:
        raise ValueError("dataset retains an unresolved interrupted save")
    if info.get("codebase_version") != "v3.0" or info.get("data_path") != DEFAULT_PATH:
        raise ValueError(
            "only original v3 datasets with the standard local data layout are supported"
        )
    feature_stats = {
        k for k, f in info["features"].items() if f["dtype"] not in ("string", "language")
    }
    if feature_stats != original_stats.keys():
        raise ValueError(
            "global statistics must cover the dataset's declared numeric and image features"
        )
    widths = _dense_widths(info["features"])
    videos = {k for k, f in info["features"].items() if f["dtype"] == "video"}
    if info.get("video_path") not in (None, VIDEO_PATH) or (
        videos and info.get("video_path") != VIDEO_PATH
    ):
        raise ValueError("unsupported local video layout")
    if any(not re.fullmatch(r"[\w.-]+", name) or name in {".", ".."} for name in videos):
        raise ValueError("invalid local video feature key")
    meta = sorted(n for n in files if n.startswith("meta/episodes/") and n.endswith(".parquet"))
    by_shard = {}
    selected_stats = {}
    count = frames = 0
    for name in meta:
        for row in _parquet_rows(root / name, None):
            ix = _index_field(row, "episode_index")
            length = _index_field(row, "length")
            if (
                ix != count
                or length <= 0
                or _index_field(row, "dataset_from_index") != frames
                or _index_field(row, "dataset_to_index") != frames + length
                or _shard(META_PATH, "meta/episodes", row) != name
            ):
                raise ValueError(
                    "episode index, frame interval or metadata shard differs from original layout"
                )
            shard = _shard(DEFAULT_PATH, "data", row)
            if shard not in files or any(
                _shard(VIDEO_PATH, f"videos/{v}", row, v) not in files for v in videos
            ):
                raise ValueError("episode references a missing data or video shard")
            by_shard.setdefault(shard, []).append((ix, frames, length))
            count += 1
            frames += length
            if ix not in selected:
                continue
            stats = {}
            for col, value in row.items():
                if col.startswith("stats/"):
                    feature, field = col[6:].rsplit("/", 1)
                    if value is None:
                        raise ValueError(f"missing per-episode statistic {col}")
                    stats.setdefault(feature, {})[field] = value
            if stats.keys() != original_stats.keys() or any(
                s.keys() != original_stats[key].keys() for key, s in stats.items()
            ):
                raise ValueError(
                    "selected per-episode statistic fields differ from original global features"
                )
            for field_name in widths:
                count_field = stats[field_name].get("count")
                if (
                    not isinstance(count_field, list)
                    or len(count_field) != 1
                    or type(count_field[0]) is not int
                    or count_field[0] != length
                ):
                    raise ValueError(
                        f"episode {ix}: {field_name} count must equal {length} frame rows"
                    )
            selected_stats[ix] = stats
    if (
        count != info["total_episodes"]
        or frames != info["total_frames"]
        or by_shard.keys() != {n for n in files if n.startswith("data/") and n.endswith(".parquet")}
    ):
        raise ValueError("closed data, metadata and info inventories disagree")
    _check_frames(root, by_shard, selected, widths)
    return _native_aggregate([selected_stats[i] for i in selected])


def _publish(staged, out):
    # A plain POSIX rename can replace an empty directory raced into the destination.
    lib = ctypes.CDLL(None, use_errno=True)
    if sys.platform == "darwin":
        result = lib.renamex_np(os.fsencode(staged), os.fsencode(out), 4)  # Darwin RENAME_EXCL
    elif sys.platform.startswith("linux") and hasattr(lib, "renameat2"):
        result = lib.renameat2(
            -100, os.fsencode(staged), -100, os.fsencode(out), 1
        )  # RENAME_NOREPLACE
    else:
        raise ValueError("exclusive directory publication requires macOS or Linux renameat2")
    if result:
        errno = ctypes.get_errno()
        raise OSError(errno, os.strerror(errno), out)


def _copy(source, target, files, stats):
    target.mkdir()
    for name in files:
        dest = target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as out:
            if name == STATS:
                out.write(canonical_json_line(stats))
            else:
                with _open(source / name) as src:
                    shutil.copyfileobj(src, out)


def _result(record, pin):
    assurance = (
        {k: record[k] for k in ("schema_id", "dense_validation")}
        if record["schema_id"] == SCHEMA
        else {}
    )
    return (
        assurance
        | {
            k: record[k]
            for k in ("selected_episode_ids", "source_index_sha256", "stats_sha256", "mode")
        }
        | {"receipt_sha256": pin}
    )


def prepare(source, ledger, out):
    source, ledger, out = map(_path, (source, ledger, out))
    if source == out or out.is_relative_to(source) or not out.parent.is_dir():
        raise ValueError("supply a fresh output outside the closed dataset")
    if out.exists():
        raise FileExistsError(out)
    files = _inventory(source)
    data = _read(ledger)
    info = _document(source, INFO, files)
    original_stats = _document(source, STATS, files)
    session, lock_sha = _session(source, ledger)
    selected = _selection(data, info["total_episodes"], session)
    stats = _derive(source, files, info, original_stats, selected)
    all_pass = len(selected) == info["total_episodes"] and stats == original_stats
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".selected-training-") as tmp:
        # Keep the published directory private, including its initially written files.
        staged = Path(tmp) / "publish"
        staged.mkdir(mode=0o700)
        actual = source
        if not all_pass:
            actual = staged / "dataset"
            _copy(source, actual, files, stats)
        stats_sha = files[STATS] if all_pass else sha256_hex(canonical_json_line(stats))
        expected = files | {STATS: stats_sha}
        if _inventory(actual) != expected or _document(actual, STATS, expected) != stats:
            raise ValueError(
                "prepared dataset read-back differs from expected bytes or selected stats"
            )
        record = {
            "schema_id": SCHEMA,
            "dense_validation": DENSE_VALIDATION,
            "mode": "ORIGINAL_ALL_PASS" if all_pass else "PRIVATE_COPY",
            "selected_episode_ids": selected,
            "original_episode_count": info["total_episodes"],
            "session_id": session,
            "photometric_lock_sha256": lock_sha,
            "ledger_sha256": sha256_hex(data),
            "source_index_sha256": canonical_digest(files),
            "source_files": files,
            "stats_sha256": stats_sha,
            "aggregation": AGGREGATION,
        }
        receipt = canonical_json_line(record)
        (staged / "receipt.json").write_bytes(receipt)
        if (
            _inventory(source) != files
            or _read(ledger) != data
            or _session(source, ledger) != (session, lock_sha)
        ):
            raise ValueError("source dataset or ledger changed during preparation")
        _publish(staged, out)
    return _result(record, sha256_hex(receipt))


def verify_view(dataset_root, ledger, receipt, receipt_sha256, *, require_dense=False):
    root, ledger, receipt = map(_path, (dataset_root, ledger, receipt))
    raw = _read(receipt)
    if sha256_hex(raw) != receipt_sha256:
        raise ValueError("receipt SHA-256 mismatch")
    record = strict_json_loads(raw)
    if require_dense and record["schema_id"] == LEGACY:
        raise ValueError(
            "historical v1 view lacks dense checks; re-prepare from the original dataset"
        )
    files = record["source_files"]
    selected = record["selected_episode_ids"]
    mode = record["mode"]
    if (
        record["schema_id"] not in (LEGACY, SCHEMA)
        or (record["schema_id"] == SCHEMA and record.get("dense_validation") != DENSE_VALIDATION)
        or record.get("aggregation") != AGGREGATION
        or mode not in ("ORIGINAL_ALL_PASS", "PRIVATE_COPY")
        or not isinstance(files, dict)
        or not {INFO, STATS, LOCK} <= files.keys()
        or canonical_digest(files) != record["source_index_sha256"]
        or not isinstance(selected, list)
        or any(type(i) is not int or i < 0 for i in selected)
    ):
        raise ValueError("invalid training view receipt")
    data = _read(ledger)
    session, lock_sha = _session(root, ledger)
    if (
        session != record.get("session_id")
        or lock_sha != record.get("photometric_lock_sha256")
        or files[LOCK] != lock_sha
    ):
        raise ValueError("session or photometric lock differs from receipt")
    if (
        sha256_hex(data) != record["ledger_sha256"]
        or _selection(data, record["original_episode_count"], session) != selected
    ):
        raise ValueError("ledger or selected episode IDs differ from receipt")
    if mode == "ORIGINAL_ALL_PASS" and (
        len(selected) != record["original_episode_count"] or files[STATS] != record["stats_sha256"]
    ):
        raise ValueError("original source cannot supply selected-only stats")
    if _inventory(root) != files | {STATS: record["stats_sha256"]}:
        raise ValueError("prepared dataset files or stats differ from receipt")
    return _result(record, receipt_sha256)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    p = subs.add_parser("prepare")
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    v = subs.add_parser("verify")
    v.add_argument("--dataset-root", type=Path, required=True)
    v.add_argument("--receipt", type=Path, required=True)
    v.add_argument("--receipt-sha256", required=True)
    v.add_argument("--print-episodes", action="store_true")
    v.add_argument(
        "--require-dense", action="store_true", help="Require the prospective dense-motion checks"
    )
    v.add_argument("--min-episodes", type=int)
    for sub in (v, p):
        sub.add_argument("--ledger", type=Path, required=True)
    args = vars(parser.parse_args(argv))
    cmd = args.pop("command")
    episode_output = args.pop("print_episodes", False)
    minimum = args.pop("min_episodes", None)
    try:
        if minimum is not None and minimum < 1:
            raise ValueError("--min-episodes must be positive")
        result = prepare(**args) if cmd == "prepare" else verify_view(**args)
        if minimum is not None and len(result["selected_episode_ids"]) < minimum:
            raise ValueError(f"verified selection has fewer than {minimum} episodes")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Training view refused: {exc}", file=sys.stderr)
        return 2
    if episode_output:
        print(",".join(map(str, result["selected_episode_ids"])))
    else:
        print(canonical_json_line(result).decode().rstrip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
