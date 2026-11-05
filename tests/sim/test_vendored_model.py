"""The vendored Menagerie tree is byte-identical to the pinned commit (appendix Table 9)."""

import hashlib
import xml.etree.ElementTree as ET
from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parents[2] / "third_party" / "menagerie" / "robotstudio_so101"
SO101_SHA256 = "982c02c027ec0c62d3459d0a6eb00dfb7dc13a451992e72ce99addc71f209805"  # Table 9


def _sums() -> list[tuple[str, str]]:
    lines = (MODEL_DIR / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    return [(digest, path) for digest, path in (line.split("  ", 1) for line in lines if line)]


def test_so101_xml_is_the_table9_model_of_record():
    assert hashlib.sha256((MODEL_DIR / "so101.xml").read_bytes()).hexdigest() == SO101_SHA256


def test_every_listed_file_matches_its_sha256():
    mismatched = [
        path
        for digest, path in _sums()
        if hashlib.sha256((MODEL_DIR / path).read_bytes()).hexdigest() != digest
    ]
    assert mismatched == []


def test_the_tree_holds_exactly_the_listed_files():
    listed = {path for _, path in _sums()} | {"SHA256SUMS", "PROVENANCE.md"}
    present = {
        p.relative_to(MODEL_DIR).as_posix()
        for p in MODEL_DIR.rglob("*")
        if p.is_file() and not p.name.startswith(".")
    }
    assert present == listed


def test_every_mesh_so101_xml_declares_is_vendored():
    root = ET.parse(MODEL_DIR / "so101.xml").getroot()
    meshes = {f"assets/{mesh.get('file')}" for mesh in root.iter("mesh") if mesh.get("file")}
    assert len(meshes) == 18
    assert meshes <= {path for _, path in _sums()}
