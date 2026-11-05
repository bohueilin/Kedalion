"""tools/vendor_menagerie.py writes files only when every SHA-256 matches."""

import hashlib
import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).resolve().parents[2] / "tools" / "vendor_menagerie.py"


def _upstream(tmp_path: Path) -> Path:
    src = tmp_path / "upstream"
    (src / "assets").mkdir(parents=True)
    (src / "a.xml").write_bytes(b"<mujoco/>")
    (src / "assets" / "m.stl").write_bytes(b"solid m")
    return src


def _run(dest: Path, base_url: str) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, str(TOOL), "--dest", str(dest), "--base-url", base_url]
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def test_tool_writes_files_whose_digests_match(tmp_path):
    src, dest = _upstream(tmp_path), tmp_path / "dest"
    dest.mkdir()
    paths = ("a.xml", "assets/m.stl")
    sums = "".join(f"{hashlib.sha256((src / p).read_bytes()).hexdigest()}  {p}\n" for p in paths)
    (dest / "SHA256SUMS").write_text(sums, encoding="utf-8")
    result = _run(dest, src.as_uri())
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "verified and wrote 2 files"
    assert (dest / "assets" / "m.stl").read_bytes() == b"solid m"


def test_tool_refuses_a_mismatch_and_writes_nothing(tmp_path):
    src, dest = _upstream(tmp_path), tmp_path / "dest"
    dest.mkdir()
    good = hashlib.sha256(b"<mujoco/>").hexdigest()
    (dest / "SHA256SUMS").write_text(f"{good}  a.xml\n{'0' * 64}  assets/m.stl\n", encoding="utf-8")
    result = _run(dest, src.as_uri())
    assert result.returncode == 1
    assert "sha256 mismatch: assets/m.stl" in result.stderr
    assert not (dest / "a.xml").exists()
