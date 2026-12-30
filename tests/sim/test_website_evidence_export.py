"""The public notebook contains only the approved projection of pinned source bytes."""

import hashlib
import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("notebook", ROOT / "tools/export_website_evidence.py")
notebook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(notebook)
PROJECTION = ROOT / "docs/design/prototype/exhibit_evidence.json"
DIGEST = "2339833b02a703d5e376f7837a24da64da7d2890405cd6dce9f9c25fa57ba652"


def test_projection_lineage_and_private_field_exclusion():
    data = PROJECTION.read_bytes()
    assert hashlib.sha256(data).hexdigest() == DIGEST
    doc = json.loads(data)
    assert len(doc["cards"]) == 6
    used = set()
    for card in doc["cards"]:
        assert set(card) == {
            "id",
            "title",
            "question",
            "method",
            "result",
            "interval",
            "scope",
            "limit",
            "sources",
        }
        for source in card["sources"] + [doc["correction_source"]]:
            assert set(source) == {"label", "sha256"}
            used.add((source["label"], source["sha256"]))
    assert used == set(notebook.PINS.values())
    assert re.search(rb"https?://|file://|@|\.npz|\.jsonl|serial_number", data) is None
    html = notebook.render_findings(doc)
    for card in doc["cards"]:
        assert f'href="#source-{card["id"]}"' in html
        assert f'id="source-{card["id"]}"' in html


@pytest.mark.parametrize("key", notebook.PINS)
def test_changed_input_bytes_never_reach_reducer(tmp_path, key):
    path = tmp_path / "tampered"
    path.write_bytes(b"- altered B complete: result")
    with pytest.raises(ValueError, match="digest mismatch"):
        notebook.read_source(key, path)


def test_recorder_and_shutdown_dates_have_distinct_sources():
    doc = json.loads(PROJECTION.read_bytes())
    assert doc["recorder_decision_date"] == "2026-12-08"
    assert doc["correction_date"] == "2026-12-07"
    assert doc["correction_source"]["sha256"] != notebook.PINS["recorder_report"][1]
    page = (ROOT / "docs/design/exhibit/corrections.html").read_text()
    recorder = page.split('id="recorder">', 1)[1].split("</article>", 1)[0]
    assert "<h2>My recorder report left out a run</h2>" in recorder
    assert 'Original decision <time datetime="2026-12-08">8 December 2026</time>' in recorder
