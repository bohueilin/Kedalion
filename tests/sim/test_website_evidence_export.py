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
DIGEST = "9fd36ee4780467f9b265f9b053406ed053dfbb17a3e68f58495a74b07f387916"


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
