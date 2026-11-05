"""Hephaestus archived_v1_bundle verifies unchanged at manifest level (design 3.9).

Copied from Hephaestus@73b3111 tests/data/archived_v1_bundle; provenance and digests
in tests/fixtures/hephaestus/PROVENANCE.md. Hephaestus' own gate verdict for this
bundle (INVALID_EVIDENCE / methodology.noise_floor) is not re-derived here: that needs
the Hephaestus gate, which Kedalion never imports.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import (
    canonical_json_bytes,
    sha256_hex,
    strict_json_loads,
)

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "tests" / "fixtures" / "hephaestus" / "archived_v1_bundle"
TOOL = REPO / "tools" / "verify_bundle.py"
# SH-4, source-pinned: Hephaestus@73b3111 tests/test_methodology_archive.py:26-33.
SH4_MANIFEST_SHA256 = "b04f7026eaa57656e2db5e586c73cb1b54efcb34bec7a726c8016fb37c5a6811"


def test_fixture_bytes_are_the_pinned_archive():
    manifest_bytes = (FIXTURE / "manifest.json").read_bytes()
    assert sha256_hex(manifest_bytes) == SH4_MANIFEST_SHA256
    assert len(sorted(FIXTURE.iterdir())) == 12


def test_hermes_semantics_reproduce_the_hephaestus_manifest_bytes():
    manifest_bytes = (FIXTURE / "manifest.json").read_bytes()
    assert canonical_json_bytes(strict_json_loads(manifest_bytes)) == manifest_bytes


def test_stdlib_verifier_accepts_the_fixture_shape(verifier):
    assert verifier.verify(FIXTURE, "hephaestus") == []
    result = subprocess.run(
        [sys.executable, "-I", str(TOOL), "--format", "hephaestus", str(FIXTURE)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout)["evidence_integrity"] == "INTERNALLY_CONSISTENT"


# SH-5, computed on a copy of the fixture: one missing, one changed, one added file.
def test_sh5_tampered_copy_names_every_change_in_group_order(tmp_path, verifier):
    copy = tmp_path / "archived_v1_bundle"
    shutil.copytree(FIXTURE, copy)
    (copy / "env.json").unlink()
    (copy / "verdict.json").write_bytes(b"{}")
    (copy / "extra.txt").write_bytes(b"x")
    assert verifier.verify(copy, "hephaestus") == [
        "missing:env.json",
        "changed:verdict.json",
        "unexpected:extra.txt",
    ]


def test_kedalion_verifiers_reject_the_hephaestus_shape(verifier):
    assert verify_bundle(FIXTURE) == ["changed:manifest.json"]
    assert verifier.verify(FIXTURE) == ["changed:manifest.json"]
