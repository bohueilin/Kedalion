"""The portable editorial edition can be rebuilt outside the checkout."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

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
    assert inspect.count("<h1>") == 1
    assert "<title>Inspect · Kedalion</title>" in inspect
    for section in ("lab", "queue", "replay", "questions", "trace", "readiness"):
        opening = inspect.split(f'<section id="{section}"', 1)[1].split("</h2>", 1)[1]
        assert opening.lstrip().startswith('<p class="result-scope">'), section
    assert "task-signed teacher increment" in inspect
    assert "Simulated executed after limits" in inspect
    findings = (tmp_path / "findings.html").read_text()
    placement = (ROOT / "docs/protocols/task1-placement-study.md").read_text()
    result = placement.split("## Results\n\n", 1)[1].split(" The table", 1)[0]
    load = re.search(r"\d+ g load", result)[0]
    grouped = f'<span class="quantity">{load}</span>'
    assert result.replace(load, grouped) in findings
    assert result in findings.replace(grouped, load)
    terminal = re.search(r"All \d+ cooperative handover terminals.*?\.", placement)[0]
    assert terminal in findings
    receipts = json.loads((ROOT / "docs/design/prototype/exhibit_evidence.json").read_text())
    act = next(card for card in receipts["cards"] if card["id"] == "act")
    assert act["result"] in (tmp_path / "index.html").read_text()
    assert "Retained locally" in findings and 'href="exhibit_evidence.json"' in findings
    assert sorted(x.name for x in (tmp_path / "sources").iterdir()) == sorted(
        x.name for x in (ROOT / "docs/design/exhibit/sources").iterdir()
    )


@pytest.mark.parametrize(
    ("before", "after"),
    [("Five of 27", "Four of 26"), ("120 g load", "119 g load"), ("All 24", "All 23")],
)
def test_placement_claims_follow_repository_source(tmp_path, monkeypatch, before, after):
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    from build_editorial_exhibit import build
    from build_website_prototype import SITE, STAGES, generate

    source = ROOT / "docs/protocols/task1-placement-study.md"
    read_text = Path.read_text

    def changed_source(path, *args, **kwargs):
        text = read_text(path, *args, **kwargs)
        return text.replace(before, after) if path == source else text

    monkeypatch.setattr(Path, "read_text", changed_source)
    build(tmp_path, generate, SITE / "study.json", SITE / "queue.json", STAGES)
    assert after in (tmp_path / "findings.html").read_text()


def test_findings_keep_scope_and_authority_qualifiers():
    exhibit = ROOT / "docs/design/exhibit"
    findings = (exhibit / "findings.html").read_text()
    assert "Sim-only placement in the deterministic model" in findings
    overview = (exhibit / "index.html").read_text()
    assert "across the enrolled queue and response settings" in overview
    trust = (exhibit / "trust.html").read_text()
    assert "No permission has been issued." in trust
    rig = (exhibit / "rig.html").read_text().split("Planned rig</h2>", 1)[1].split("</p>", 1)[0]
    assert all(word in rig for word in ("will share", "will capture", "will carry", "will seat"))
    inspect = (exhibit / "inspect.html").read_text()
    assert "With current timestamps" in inspect
