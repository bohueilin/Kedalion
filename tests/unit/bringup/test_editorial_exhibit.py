"""The portable editorial edition can be rebuilt outside the checkout."""

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_portable_edition(tmp_path):
    outputs = []
    for name in ("first", "again"):
        directory = tmp_path / name
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools/build_website_prototype.py"),
                "--exhibit-dir",
                str(directory),
            ],
            check=True,
        )
        outputs.append(
            {
                p.relative_to(directory): hashlib.sha256(p.read_bytes()).digest()
                for p in directory.rglob("*")
                if p.is_file()
            }
        )
    assert outputs[0] == outputs[1]
    committed = ROOT / "docs/design/exhibit"
    assert outputs[0] == {
        p.relative_to(committed): hashlib.sha256(p.read_bytes()).digest()
        for p in committed.rglob("*")
        if p.is_file()
    }
    for route in ("index", "rig", "how", "findings", "corrections", "roadmap", "trust", "inspect"):
        assert Path(route + ".html") in outputs[0]
    assert (tmp_path / "first/roadmap.html").read_text().count('class="owner-step"') == 44


def test_evidence_scope_and_source_availability(tmp_path):
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools/build_website_prototype.py"),
            "--exhibit-dir",
            str(tmp_path),
        ],
        check=True,
    )
    inspect = (tmp_path / "inspect.html").read_text()
    for section in ("lab", "queue", "replay", "questions", "trace", "readiness"):
        opening = inspect.split(f'<section id="{section}"', 1)[1].split("</h1>", 1)[1]
        assert opening.lstrip().startswith('<p class="result-scope">'), section
    assert "task-signed teacher increment" in inspect
    assert "Simulated executed after limits" in inspect
    findings = (tmp_path / "findings.html").read_text()
    assert "Five of 27" in findings and "24 inherited" in findings
    assert "Retained locally" in findings and 'href="exhibit_evidence.json"' in findings
    assert sorted(x.name for x in (tmp_path / "sources").iterdir()) == sorted(
        x.name for x in (ROOT / "docs/design/exhibit/sources").iterdir()
    )
