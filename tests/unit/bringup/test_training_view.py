"""Publication and source custody for selected-episode normalization, with no model training."""

import json

import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex

DATA = "data/chunk-000/file-000.parquet"
EP = "meta/episodes/chunk-000/file-000.parquet"
VIDEO = "videos/observation.images.wrist/chunk-000/file-000.mp4"
DP = "data/chunk-{chunk_index:03d}/file-{file_index:03d}.parquet"
VP = "videos/{video_key}/chunk-{chunk_index:03d}/file-{file_index:03d}.mp4"


def put(root, rel, raw):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return path


@pytest.fixture
def inputs(tmp_path):
    src = tmp_path / "source"
    ledger = tmp_path / "gate1_ledger.jsonl"
    put(
        src,
        "meta/info.json",
        canonical_json_line(
            {
                "codebase_version": "v3.0",
                "features": {
                    "action": {"dtype": "float32", "shape": [1]},
                    "observation.state": {"dtype": "float32", "shape": [1]},
                    "observation.images.wrist": {"dtype": "video"},
                },
                "total_episodes": 2,
                "total_frames": 3,
                "data_path": DP,
                "video_path": VP,
            }
        ),
    )
    put(
        src,
        "meta/stats.json",
        canonical_json_line(
            {
                "action": {"count": [3], "mean": [11.0]},
                "observation.state": {"count": [3], "mean": [11.0]},
                "observation.images.wrist": {"count": [3], "mean": [[[0.25]], [[0.5]], [[0.75]]]},
            }
        ),
    )
    put(src, "meta/tasks.parquet", b"task-bytes")
    put(src, VIDEO, b"synthetic-video-bytes")
    lock = canonical_json_line({"session_id": "s-one", "locks": {}})
    put(src, "meta/photometric_lock.json", lock)
    put(tmp_path, "photometric_lock.json", lock)
    put(src, ".cache/huggingface/stale", b"cache metadata")
    meta = []
    for i, (length, first, mean) in enumerate([(2, 0, 2.0), (1, 2, 29.0)]):
        meta.append(
            {
                "episode_index": i,
                "length": length,
                "dataset_from_index": first,
                "dataset_to_index": first + length,
                "meta/episodes/chunk_index": 0,
                "meta/episodes/file_index": 0,
                "data/chunk_index": 0,
                "data/file_index": 0,
                "videos/observation.images.wrist/chunk_index": 0,
                "videos/observation.images.wrist/file_index": 0,
                "stats/action/count": [length],
                "stats/observation.state/count": [length],
                "stats/observation.state/mean": [mean],
                "stats/action/mean": [mean],
                "stats/observation.images.wrist/count": [length],
                "stats/observation.images.wrist/mean": [[[0.25]], [[0.5]], [[0.75]]],
            }
        )
    put(src, EP, canonical_json_line(meta))
    put(
        src,
        DATA,
        canonical_json_line(
            [
                {
                    "index": 0,
                    "action": [2.0],
                    "observation.state": [2.0],
                    "episode_index": 0,
                    "frame_index": 0,
                },
                {
                    "index": 1,
                    "action": [2.0],
                    "observation.state": [2.0],
                    "episode_index": 0,
                    "frame_index": 1,
                },
                {
                    "index": 2,
                    "action": [29.0],
                    "observation.state": [29.0],
                    "episode_index": 1,
                    "frame_index": 0,
                },
            ]
        ),
    )
    ledger.write_bytes(
        b"".join(
            canonical_json_line({"episode_index": i, "verdict": v, "session_id": "s-one"})
            for i, v in [(0, "PASS"), (1, "PASS"), (0, "HOLD")]
        )
    )
    return src, ledger, tmp_path / "prepared"


def native_fake(monkeypatch):
    from kedalion.bringup import training_view as view

    def rows(path, columns):
        for row in json.loads(path.read_bytes()):
            yield row if columns is None else {k: row[k] for k in columns if k in row}

    def aggregate(stats):
        n = sum(s["action"]["count"][0] for s in stats)
        return {
            "observation.images.wrist": {
                "count": [n],
                "mean": stats[0]["observation.images.wrist"]["mean"],
            },
            "observation.state": {
                "count": [n],
                "mean": [
                    sum(
                        s["observation.state"]["count"][0] * s["observation.state"]["mean"][0]
                        for s in stats
                    )
                    / n
                ],
            },
            "action": {
                "count": [n],
                "mean": [sum(s["action"]["count"][0] * s["action"]["mean"][0] for s in stats) / n],
            },
        }

    monkeypatch.setattr(view, "_parquet_rows", rows)
    monkeypatch.setattr(view, "_native_aggregate", aggregate)
    return view


def test_prepare_selects_latest_pass_and_preserves_original_layout_and_immutable_bytes(
    inputs, monkeypatch
):
    view = native_fake(monkeypatch)
    src, ledger, out = inputs
    result = view.prepare(src, ledger, out)
    assert result["selected_episode_ids"] == [1] and result["mode"] == "PRIVATE_COPY"
    assert json.loads((out / "dataset/meta/stats.json").read_bytes())["action"] == {
        "count": [1],
        "mean": [29.0],
    }
    assert json.loads((src / "meta/stats.json").read_bytes())["action"]["mean"] == [11.0]
    for rel in (
        DATA,
        EP,
        VIDEO,
        "meta/tasks.parquet",
        "meta/info.json",
        "meta/photometric_lock.json",
    ):
        assert (out / "dataset" / rel).read_bytes() == (src / rel).read_bytes()
        assert not (out / "dataset" / rel).samefile(src / rel)
    assert not (out / "dataset/.cache").exists()
    receipt = out / "receipt.json"
    check = view.verify_view(out / "dataset", ledger, receipt, result["receipt_sha256"])
    assert check == result
    assert check["stats_sha256"] == sha256_hex((out / "dataset/meta/stats.json").read_bytes())


def test_all_pass_exact_native_numbers_use_original_without_copy(inputs, monkeypatch):
    view = native_fake(monkeypatch)
    src, ledger, out = inputs
    with ledger.open("ab") as f:
        f.write(canonical_json_line({"episode_index": 0, "verdict": "PASS", "session_id": "s-one"}))
    result = view.prepare(src, ledger, out)
    assert result["mode"] == "ORIGINAL_ALL_PASS" and result["selected_episode_ids"] == [0, 1]
    assert not (out / "dataset").exists()
    assert view.verify_view(src, ledger, out / "receipt.json", result["receipt_sha256"]) == result


@pytest.mark.parametrize(
    "change", ["tamper_data", "tamper_ledger", "wrong_pin", "new_file", "swap_link", "tamper_stats"]
)
def test_verifier_rejects_changed_dataset_or_selection(inputs, monkeypatch, change):
    view = native_fake(monkeypatch)
    src, ledger, out = inputs
    result = view.prepare(src, ledger, out)
    root = out / "dataset"
    pin = result["receipt_sha256"]
    if change == "tamper_data":
        (root / DATA).write_bytes(b"modified")
    if change == "tamper_ledger":
        ledger.write_bytes(ledger.read_bytes() + b"\n")
    if change == "wrong_pin":
        pin = "0" * 64
    if change == "new_file":
        put(root, "meta/other.json", b"{}")
    if change == "swap_link":
        (root / VIDEO).unlink()
        (root / VIDEO).symlink_to(src / VIDEO)
    if change == "tamper_stats":
        (root / "meta/stats.json").write_bytes((src / "meta/stats.json").read_bytes())
    with pytest.raises(ValueError):
        view.verify_view(root, ledger, out / "receipt.json", pin)


@pytest.mark.parametrize(
    "change",
    [
        "existing_empty",
        "existing_file",
        "link_source",
        "link_parent",
        "within_source",
        "metadata_missing",
        "bad_indices",
        "missing_media",
        "ledger_not_complete",
        "empty_selection",
        "source_mutates",
        "source_stat_missing",
    ],
)
def test_refuses_partial_or_ambiguous_source_without_publication(inputs, monkeypatch, change):
    view = native_fake(monkeypatch)
    src, ledger, out = inputs
    if change == "existing_empty":
        out.mkdir()
    if change == "existing_file":
        out.write_bytes(b"keep")
    if change == "link_source":
        (src / VIDEO).unlink()
        (src / VIDEO).symlink_to(ledger)
    if change == "link_parent":
        link = src.parent / "via"
        link.symlink_to(src.parent, target_is_directory=True)
        out = link / "ready"
    if change == "within_source":
        out = src / "nested"
    if change == "metadata_missing":
        (src / EP).unlink()
    if change == "bad_indices":
        rows = json.loads((src / DATA).read_bytes())
        rows[-1]["episode_index"] = 0
        put(src, DATA, canonical_json_line(rows))
    if change == "missing_media":
        (src / VIDEO).unlink()
    if change == "ledger_not_complete":
        ledger.write_bytes(canonical_json_line({"episode_index": 1, "verdict": "PASS"}))
    if change == "empty_selection":
        with ledger.open("ab") as f:
            f.write(canonical_json_line({"episode_index": 1, "verdict": "HOLD"}))
    if change == "source_mutates":
        original = view._native_aggregate

        def aggregate(stats):
            (src / VIDEO).write_bytes(b"different")
            return original(stats)

        monkeypatch.setattr(view, "_native_aggregate", aggregate)
    if change == "source_stat_missing":
        rows = json.loads((src / EP).read_bytes())
        del rows[1]["stats/action/mean"]
        put(src, EP, canonical_json_line(rows))
    with pytest.raises((OSError, ValueError)):
        view.prepare(src, ledger, out)
    if change == "existing_empty":
        assert out.is_dir() and list(out.iterdir()) == []
    elif change == "existing_file":
        assert out.read_bytes() == b"keep"
    else:
        assert not out.exists()


def test_shell_view_only_prints_original_episodes_after_the_requested_minimum(
    inputs, monkeypatch, capsys
):
    view = native_fake(monkeypatch)
    src, ledger, out = inputs
    result = view.prepare(src, ledger, out)
    cli = [
        "verify",
        "--dataset-root",
        str(out / "dataset"),
        "--ledger",
        str(ledger),
        "--receipt",
        str(out / "receipt.json"),
        "--receipt-sha256",
        result["receipt_sha256"],
    ]
    assert view.main([*cli, "--print-episodes", "--min-episodes", "1"]) == 0
    assert capsys.readouterr().out == "1\n"
    assert view.main([*cli, "--print-episodes", "--min-episodes", "100"]) == 2
    captured = capsys.readouterr()
    assert not captured.out and "100" in captured.err
    assert view.main(cli) == 0
    assert json.loads(capsys.readouterr().out) == result


@pytest.mark.parametrize(
    "change", ["bool_selected", "unknown_estimator", "stats_receipt_undelimited"]
)
def test_rejects_ill_typed_or_unknown_receipts_even_with_a_supplied_pin(
    inputs, monkeypatch, change
):
    view = native_fake(monkeypatch)
    src, ledger, out = inputs
    view.prepare(src, ledger, out)
    receipt = out / "receipt.json"
    obj = json.loads(receipt.read_bytes())
    if change == "bool_selected":
        obj["selected_episode_ids"] = [True]
    if change == "unknown_estimator":
        obj["aggregation"] = "custom"
    if change == "stats_receipt_undelimited":
        del obj["source_files"]["meta/stats.json"]
        from kedalion.evidence.canonical import canonical_digest

        obj["source_index_sha256"] = canonical_digest(obj["source_files"])
    receipt.write_bytes(canonical_json_line(obj))
    with pytest.raises(ValueError):
        view.verify_view(out / "dataset", ledger, receipt, sha256_hex(receipt.read_bytes()))


@pytest.mark.parametrize(
    "wrong", ["different_lock", "different_session", "missing_id", "missing_lock"]
)
def test_a_full_identically_numbered_ledger_still_needs_same_session(inputs, monkeypatch, wrong):
    view = native_fake(monkeypatch)
    src, ledger, out = inputs
    lock = ledger.with_name("photometric_lock.json")
    if wrong == "different_lock":
        lock.write_bytes(canonical_json_line({"session_id": "s-other", "locks": {}}))
    if wrong == "missing_lock":
        lock.unlink()
    if wrong in ("different_session", "missing_id"):
        rows = [json.loads(line) for line in ledger.read_bytes().splitlines()]
        for row in rows:
            if wrong == "different_session":
                row["session_id"] = "s-other"
            else:
                del row["session_id"]
        ledger.write_bytes(b"".join(canonical_json_line(row) for row in rows))
    with pytest.raises((OSError, ValueError)):
        view.prepare(src, ledger, out)
    assert not out.exists()


def test_verifier_rechecks_session_lock_even_when_ledger_and_stats_unchanged(inputs, monkeypatch):
    view = native_fake(monkeypatch)
    src, ledger, out = inputs
    result = view.prepare(src, ledger, out)
    ledger.with_name("photometric_lock.json").write_bytes(b"{}")
    with pytest.raises(ValueError):
        view.verify_view(out / "dataset", ledger, out / "receipt.json", result["receipt_sha256"])


def test_single_episode_also_uses_lerobots_stat_validator_and_aggregator(monkeypatch):
    import sys
    from types import SimpleNamespace

    from kedalion.bringup import training_view as view

    called = []
    from kedalion.lerobot_adapters import training_stats

    monkeypatch.setattr(training_stats, "version", lambda d: "0.6.1")

    def native(values):
        called.append(values)
        return {"native": "result"}

    monkeypatch.setitem(
        sys.modules, "lerobot.datasets.compute_stats", SimpleNamespace(aggregate_stats=native)
    )
    monkeypatch.setitem(
        sys.modules, "lerobot.datasets.utils", SimpleNamespace(serialize_dict=lambda d: d)
    )
    assert view._native_aggregate([{"action": {"count": [1], "mean": [1.0]}}]) == {
        "native": "result"
    }
    assert len(called) == 1 and len(called[0]) == 1


def test_verifier_rejects_an_in_place_change_before_hash_scan_finishes(inputs, monkeypatch):
    view = native_fake(monkeypatch)
    src, ledger, out = inputs
    result = view.prepare(src, ledger, out)
    video = out / "dataset" / VIDEO
    native = view.hashlib.file_digest

    def change_after_read(handle, name):
        digest = native(handle, name)
        if handle.fileno() >= 0 and view.os.path.samestat(
            view.os.fstat(handle.fileno()), video.stat()
        ):
            video.write_bytes(b"changed while read-back was still in progress")
        return digest

    monkeypatch.setattr(view.hashlib, "file_digest", change_after_read)
    with pytest.raises(ValueError, match="changed"):
        view.verify_view(out / "dataset", ledger, out / "receipt.json", result["receipt_sha256"])


def test_open_refuses_parent_replaced_after_initial_validation(inputs, monkeypatch):
    view = native_fake(monkeypatch)
    src, ledger, _ = inputs
    directory = src / "meta"
    outside = src.parent / "redirect"
    outside.mkdir()
    (outside / "info.json").write_bytes(b"unrelated")
    checked = view._path

    def change_during_open(path):
        result = checked(path)
        if path == directory / "info.json":
            directory.rename(src / "saved")
            directory.symlink_to(outside, target_is_directory=True)
        return result

    monkeypatch.setattr(view, "_path", change_during_open)
    with pytest.raises((OSError, ValueError)):
        view._read(directory / "info.json")


def test_existing_empty_directory_raced_into_publication_remains_in_place(inputs, monkeypatch):
    view = native_fake(monkeypatch)
    src, ledger, out = inputs
    publish = view._publish

    def race(staged, target):
        target.mkdir()
        return publish(staged, target)

    monkeypatch.setattr(view, "_publish", race)
    with pytest.raises(FileExistsError):
        view.prepare(src, ledger, out)
    assert list(out.iterdir()) == []


def test_cli_refuses_a_non_object_source_lock(inputs, monkeypatch, capsys):
    view = native_fake(monkeypatch)
    src, ledger, out = inputs
    (src / view.LOCK).write_bytes(b"[]")
    ledger.with_name("photometric_lock.json").write_bytes(b"[]")
    assert (
        view.main(["prepare", "--source", str(src), "--ledger", str(ledger), "--out", str(out)])
        == 2
    )
    assert not capsys.readouterr().out and not out.exists()


def test_declared_state_required_even_if_missing_from_both_statistics_sources(inputs, monkeypatch):
    view = native_fake(monkeypatch)
    src, ledger, out = inputs
    # Existing selected and original archives agree with each other and each silently omits state.
    doc = json.loads((src / "meta/info.json").read_bytes())
    assert "observation.state" in doc["features"]
    global_stats = json.loads((src / "meta/stats.json").read_bytes())
    del global_stats["observation.state"]
    put(src, "meta/stats.json", canonical_json_line(global_stats))
    episodes = json.loads((src / EP).read_bytes())
    for ep in episodes:
        for field in ("count", "mean"):
            del ep["stats/observation.state/" + field]
    put(src, EP, canonical_json_line(episodes))
    with pytest.raises(ValueError, match="feature"):
        view.prepare(src, ledger, out)
    assert not out.exists()
