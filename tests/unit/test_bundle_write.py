import shutil
import subprocess

import pytest

from kedalion.evidence.bundle import (
    BUNDLE_DOMAIN,
    INTEGRITY_LIMITATION,
    MANIFEST,
    SHA256SUMS,
    write_manifest,
    write_sha256sums,
)
from kedalion.evidence.canonical import canonical_json_line, sha256_hex

# SH-1, source-pinned: Hephaestus@73b3111 tests/test_bundle.py:46-63.
ENV_SHA = "926f616aef61cbc05498abbb584d6ce2b440e95dc9094b5130e568c6d26ad664"
TIMINGS_SHA = "e5293ff8acec8f419d53aa7bcc6790606614c6b0fde10faeef5272330c47a1ea"
SH1_FILES = {"env.json": ENV_SHA, "raw/timings.bin": TIMINGS_SHA}
# KB-1, computed: Kedalion manifest.json bytes for the SH-1 payload.
KB1_MANIFEST_SHA256 = "98c17eae5c581800454888dcc0cf71d518ef027cb88c74e4200c331e584d3ddb"
KB1_SHA256SUMS = (
    f"{ENV_SHA}  env.json\n{KB1_MANIFEST_SHA256}  manifest.json\n{TIMINGS_SHA}  raw/timings.bin\n"
).encode("ascii")


def _sh1_bundle(root):
    (root / "raw").mkdir()
    (root / "env.json").write_bytes(b'{"os":"test"}')
    (root / "raw" / "timings.bin").write_bytes(b"cold\x00warm")
    return root


def test_integrity_limitation_is_the_hermes_sentence_verbatim():
    # Hermes@5c44823 src/hermes/evidence/artifacts.py:65-68
    assert INTEGRITY_LIMITATION == (
        "Local SHA-256 chaining is tamper-evident, not independently authenticated; a "
        "party able to rewrite the complete bundle can recompute every local digest."
    )


def test_sh1_manifest_files_and_kb1_bytes(tmp_path):
    bundle = _sh1_bundle(tmp_path)
    manifest = write_manifest(bundle)
    assert manifest == {
        "domain": BUNDLE_DOMAIN,
        "files": SH1_FILES,
        "integrity_limitation": INTEGRITY_LIMITATION,
        "schema_version": 1,
    }
    stored = (bundle / MANIFEST).read_bytes()
    assert stored == canonical_json_line(manifest)
    assert sha256_hex(stored) == KB1_MANIFEST_SHA256


def test_kb1_sha256sums_mirrors_manifest_and_covers_it(tmp_path):
    bundle = _sh1_bundle(tmp_path)
    write_manifest(bundle)
    assert write_sha256sums(bundle) == bundle / SHA256SUMS
    assert (bundle / SHA256SUMS).read_bytes() == KB1_SHA256SUMS


def test_manifest_skips_reserved_top_level_names_only(tmp_path):
    bundle = _sh1_bundle(tmp_path)
    (bundle / SHA256SUMS).write_bytes(b"stale\n")
    (bundle / "sub").mkdir()
    (bundle / "sub" / MANIFEST).write_bytes(b"{}\n")
    files = write_manifest(bundle)["files"]
    assert sorted(files) == ["env.json", "raw/timings.bin", "sub/manifest.json"]


def test_symlinks_and_unsupported_names_are_refused(tmp_path):
    bundle = _sh1_bundle(tmp_path)
    (bundle / "linked.txt").symlink_to(bundle / "env.json")
    with pytest.raises(ValueError, match="symlink:linked.txt"):
        write_manifest(bundle)
    (bundle / "linked.txt").unlink()
    (bundle / "a\\b.txt").write_bytes(b"x")
    with pytest.raises(ValueError, match="unsupported:"):
        write_manifest(bundle)


@pytest.mark.parametrize(
    "command",
    [["shasum", "-a", "256", "-c", SHA256SUMS], ["sha256sum", "-c", SHA256SUMS]],
)
def test_system_checksum_tools_accept_sha256sums(tmp_path, command):
    if shutil.which(command[0]) is None:
        pytest.skip(f"{command[0]} is not installed on this runner")
    bundle = _sh1_bundle(tmp_path)
    write_manifest(bundle)
    write_sha256sums(bundle)
    result = subprocess.run(command, check=False, cwd=bundle, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines() == [
        "env.json: OK",
        "manifest.json: OK",
        "raw/timings.bin: OK",
    ]
