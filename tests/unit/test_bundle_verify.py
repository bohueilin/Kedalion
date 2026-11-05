import json

import pytest

from kedalion.evidence.bundle import (
    MANIFEST,
    SHA256SUMS,
    verify_bundle,
    write_manifest,
    write_sha256sums,
)
from kedalion.evidence.canonical import canonical_json_line, strict_json_loads
from kedalion.evidence.trace import write_chain


def _sealed(root):
    (root / "raw").mkdir()
    (root / "env.json").write_bytes(b'{"os":"test"}\n')
    (root / "raw" / "timings.bin").write_bytes(b"cold\x00warm")
    write_chain(root / "events.jsonl", [{"event": "a"}, {"event": "b"}])
    write_manifest(root)
    write_sha256sums(root)
    return root


def test_freshly_written_bundle_has_no_problems(tmp_path):
    assert verify_bundle(_sealed(tmp_path)) == []


def test_payload_mismatch_vocabulary_in_group_order(tmp_path):
    bundle = _sealed(tmp_path)
    (bundle / "env.json").unlink()
    (bundle / "raw" / "timings.bin").write_bytes(b"edited")
    (bundle / "extra.txt").write_bytes(b"x")
    assert verify_bundle(bundle) == [
        "missing:env.json",
        "changed:raw/timings.bin",
        "unexpected:extra.txt",
    ]


def test_finder_metadata_file_is_unexpected(tmp_path):
    bundle = _sealed(tmp_path)
    (bundle / ".DS_Store").write_bytes(b"\x00")
    assert verify_bundle(bundle) == ["unexpected:.DS_Store"]


def test_symlink_inside_bundle_is_named(tmp_path):
    bundle = _sealed(tmp_path)
    (bundle / "linked.txt").symlink_to(bundle / "env.json")
    assert verify_bundle(bundle) == ["symlink:linked.txt"]


def test_missing_manifest_is_the_only_entry(tmp_path):
    bundle = _sealed(tmp_path)
    (bundle / MANIFEST).unlink()
    assert verify_bundle(bundle) == [f"missing:{MANIFEST}"]


def _pretty(manifest):
    return json.dumps(manifest, indent=2, sort_keys=True).encode() + b"\n"


def _no_lf(manifest):
    return canonical_json_line(manifest)[:-1]


def _set(key, value):
    def mutate(manifest):
        return canonical_json_line({**manifest, key: value})

    return mutate


def _add_file(path, digest):
    def mutate(manifest):
        return canonical_json_line({**manifest, "files": {**manifest["files"], path: digest}})

    return mutate


def _nan_token(manifest):
    return canonical_json_line(manifest).replace(b'"schema_version":1', b'"schema_version":NaN')


@pytest.mark.parametrize(
    "mutate",
    [
        _pretty,
        _no_lf,
        _set("schema_version", True),
        _set("schema_version", 1.0),
        _set("domain", "hermes.bundle.v1"),
        _set("integrity_limitation", "Local hashes are fine."),
        _set("extra", 1),
        _add_file("../outside.txt", "0" * 64),
        _add_file("env2.json", "A" * 64),
        _add_file(SHA256SUMS, "0" * 64),
        _nan_token,
    ],
)
def test_malformed_manifest_is_changed_manifest(tmp_path, mutate):
    bundle = _sealed(tmp_path)
    manifest = strict_json_loads((bundle / MANIFEST).read_bytes())
    (bundle / MANIFEST).write_bytes(mutate(manifest))
    assert verify_bundle(bundle) == [f"changed:{MANIFEST}"]


def test_sha256sums_missing_or_edited(tmp_path):
    bundle = _sealed(tmp_path)
    sums = (bundle / SHA256SUMS).read_bytes()
    (bundle / SHA256SUMS).unlink()
    assert verify_bundle(bundle) == [f"missing:{SHA256SUMS}"]
    (bundle / SHA256SUMS).write_bytes(sums.replace(b"  env.json", b" *env.json"))
    assert verify_bundle(bundle) == [f"changed:{SHA256SUMS}"]


def test_payload_edit_is_reported_once_not_twice(tmp_path):
    bundle = _sealed(tmp_path)
    (bundle / "env.json").write_bytes(b"{}\n")
    assert verify_bundle(bundle) == ["changed:env.json"]


def test_remanifest_without_new_sums_is_caught(tmp_path):
    bundle = _sealed(tmp_path)
    (bundle / "env.json").write_bytes(b"{}\n")
    write_manifest(bundle)
    assert verify_bundle(bundle) == [f"changed:{SHA256SUMS}"]


def test_broken_chain_survives_resealing_and_is_named(tmp_path):
    bundle = _sealed(tmp_path)
    lines = (bundle / "events.jsonl").read_bytes().splitlines(keepends=True)
    lines[1] = lines[1].replace(b'"event":"b"', b'"event":"z"')
    (bundle / "events.jsonl").write_bytes(b"".join(lines))
    write_manifest(bundle)
    write_sha256sums(bundle)
    assert verify_bundle(bundle) == ["chain:events.jsonl:current hash mismatch at sequence 1"]
