"""The stdlib verifier and kedalion.evidence.bundle must give identical answers."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from kedalion.evidence.bundle import (
    MANIFEST,
    SHA256SUMS,
    verify_bundle,
    write_manifest,
    write_sha256sums,
)
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.evidence.trace import write_chain

TOOL = Path(__file__).resolve().parents[2] / "tools" / "verify_bundle.py"


def test_tool_canonical_json_and_strict_parsing_match_the_contract(verifier):
    value = {"b": [1, 2.5, None], "a": "K\u00e9dalion \u2713"}
    assert verifier.canonical(value) == canonical_json_bytes(value)
    assert verifier.strict_loads(b'{"x": 1.5}') == {"x": 1.5}
    for bad in (b'{"a": 1, "a": 2}', b'{"a": NaN}', b'{"a": 1e999}'):
        with pytest.raises(ValueError):
            verifier.strict_loads(bad)


def _sealed(root):
    (root / "videos").mkdir(parents=True)
    (root / "env.json").write_bytes(b'{"os":"test"}\n')
    (root / "videos" / "top.mp4").write_bytes(b"\x00\x01")
    write_chain(root / "steps.jsonl", [{"tick": 0}, {"tick": 1}])
    write_manifest(root)
    write_sha256sums(root)
    return root


def _nothing(bundle):
    pass


def _edit_payload(bundle):
    (bundle / "videos" / "top.mp4").write_bytes(b"\x00")


def _remove_payload(bundle):
    (bundle / "env.json").unlink()


def _add_file(bundle):
    (bundle / "notes.txt").write_bytes(b"x")


def _pretty_manifest(bundle):
    manifest = json.loads((bundle / MANIFEST).read_bytes())
    (bundle / MANIFEST).write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")


def _edit_sums(bundle):
    (bundle / SHA256SUMS).write_bytes(b"")


def _remove_sums(bundle):
    (bundle / SHA256SUMS).unlink()


def _break_chain(bundle):
    data = (bundle / "steps.jsonl").read_bytes().replace(b'"tick":1', b'"tick":9')
    (bundle / "steps.jsonl").write_bytes(data)
    write_manifest(bundle)
    write_sha256sums(bundle)


def _symlink(bundle):
    (bundle / "link.json").symlink_to(bundle / "env.json")


MUTATIONS = [
    _nothing,
    _edit_payload,
    _remove_payload,
    _add_file,
    _pretty_manifest,
    _edit_sums,
    _remove_sums,
    _break_chain,
    _symlink,
]


@pytest.mark.parametrize("mutate", MUTATIONS, ids=[m.__name__ for m in MUTATIONS])
def test_tool_and_package_agree(tmp_path, verifier, mutate):
    bundle = _sealed(tmp_path)
    mutate(bundle)
    assert verifier.verify(bundle) == verify_bundle(bundle)


def test_tool_and_package_agree_on_the_named_broken_chain(tmp_path, verifier):
    bundle = _sealed(tmp_path)
    _break_chain(bundle)
    expected = ["chain:steps.jsonl:current hash mismatch at sequence 1"]
    assert verifier.verify(bundle) == expected == verify_bundle(bundle)


@pytest.mark.parametrize(("mutate", "code"), [(_nothing, 0), (_edit_payload, 1)])
def test_cli_exit_codes_and_report(tmp_path, mutate, code):
    bundle = _sealed(tmp_path / "run-0001")
    mutate(bundle)
    result = subprocess.run(
        [sys.executable, "-I", str(TOOL), str(bundle)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == code, result.stderr
    report = json.loads(result.stdout)
    assert report["bundle"] == "run-0001"
    assert report["format"] == "kedalion"
    assert report["evidence_integrity"] == (
        "INTERNALLY_CONSISTENT" if code == 0 else "INVALID_EVIDENCE"
    )


def test_cli_usage_error_exits_2():
    result = subprocess.run(
        [sys.executable, "-I", str(TOOL), "--format", "zip"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "invalid choice: 'zip'" in result.stderr


def test_hephaestus_format_accepts_the_sh1_two_key_manifest(tmp_path, verifier):
    (tmp_path / "raw").mkdir()
    (tmp_path / "env.json").write_bytes(b'{"os":"test"}')
    (tmp_path / "raw" / "timings.bin").write_bytes(b"cold\x00warm")
    # SH-1: Hephaestus write_manifest output, canonical bytes with no trailing LF.
    (tmp_path / MANIFEST).write_bytes(
        b'{"files":{"env.json":"926f616aef61cbc05498abbb584d6ce2b440e95dc9094b51'
        b'30e568c6d26ad664","raw/timings.bin":"e5293ff8acec8f419d53aa7bcc6790606'
        b'614c6b0fde10faeef5272330c47a1ea"},"schema_version":1}'
    )
    assert verifier.verify(tmp_path, "hephaestus") == []
    assert verifier.verify(tmp_path) == [f"changed:{MANIFEST}"]
