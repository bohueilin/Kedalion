"""Keep the public exhibit tied to the enrolled queue comparison and actual issued targets."""

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "docs/design/prototype"
EXPORTER = ROOT / "tools/export_website_queue.py"


def exporter():
    assert EXPORTER.is_file(), "missing verified queue exporter"
    spec = importlib.util.spec_from_file_location("queue_export", EXPORTER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_trace_selection_keeps_proposal_distinct_from_held_write():
    module = exporter()
    trace = []
    for tick, reaction, proposal, applied in [
        (0, "NONE", 0.1, 0.1),
        (1, "NONE", 0.2, 0.2),
        (2, "SKIP_INFERENCE", 0.3, 0.3),
        (3, "HOLD", 0.4, 0.3),
        (4, "HOLD", 0.5, 0.3),
    ]:
        trace.append(
            {
                "tick": tick,
                "liveness_reaction": reaction,
                "supervisor_state": "HOLD" if tick >= 3 else "TELEOP_RECORD",
                "source_ancestry": [{"source_tick": 0, "horizon": tick, "commit_seq": 1}],
                "issue_outcome": "held" if tick >= 3 else "sent",
                "monitor_camera_age_s": tick / 30,
                "proposal": {module.JOINT: proposal},
                "applied": {module.JOINT: applied},
            }
        )
    rows = module.trace_rows(trace, 1)
    assert [r["tick"] for r in rows] == [0, 1, 2, 3]
    assert rows[-1]["proposal_deg"] == 0.4 and rows[-1]["applied_deg"] == 0.3
    assert rows[-1]["source_ancestry"] == trace[3]["source_ancestry"]


def test_exporter_rejects_changed_source(tmp_path):
    module = exporter()
    sample = tmp_path / "report.json"
    sample.write_bytes(b"initial report")
    digest = hashlib.sha256(sample.read_bytes()).hexdigest()
    assert module.read_pinned(sample, digest) == b"initial report"
    sample.write_bytes(b"changed report")
    with pytest.raises(ValueError, match="digest"):
        module.read_pinned(sample, digest)


def test_published_extract_reproduces_the_registered_comparison_and_stop():
    path = SITE / "queue.json"
    assert path.is_file(), "queue exhibit has no verified extract"
    view = json.loads(path.read_bytes())
    assert (view["case_count"], view["tick_count"]) == (175, 19600)
    assert (
        view["report_sha256"] == "0fb18bb2cfb4f834507afc076a7b7fbc2eb3cc0e86e74045db6e01e8ce4e5aed"
    )
    assert (
        view["protocol_sha256"]
        == hashlib.sha256(
            (ROOT / "docs/protocols/feed-fault-bench-v2.json").read_bytes()
        ).hexdigest()
    )
    assert len(view["conditions"]) == 7
    assert view["conditions"]["camera_stopped"]["ticks_to_hold"] == {"min": 4, "max": 4}
    assert view["conditions"]["frame_absent"]["changed_target_ticks_after_onset"] == {
        "min": 0,
        "max": 0,
    }
    assert view["conditions"]["frozen_content"]["hold_cases"] == 0
    selected = view["selected"]
    assert selected["onset_tick"] == 24 and selected["condition"] == "camera_stopped"
    assert [r["tick"] for r in selected["rows"]] == [23, 24, 25, 26, 27, 28]
    terminal = selected["rows"][-1]
    assert terminal["issue_outcome"] == "held"
    assert terminal["proposal_deg"] == pytest.approx(0.560408)
    assert terminal["applied_deg"] == pytest.approx(0.540408)


def test_homepage_camera_correction_uses_both_retained_studies():
    data = json.loads((SITE / "queue.json").read_bytes())
    assert data["baseline"]["stopped_delay"] == {"min": 5, "max": 5}
    assert (
        data["baseline"]["report_sha256"]
        == "bff8659c3b70a2a0749839c00ccf74bc2f19a23de9600184aa71012ce02a67c5"
    )
    lab = (
        (SITE / "index.html")
        .read_text()
        .split('<section id="lab"', 1)[1]
        .split('<article class="coverage-panel">', 1)[0]
    )
    assert "5 to 4 ticks" in lab and "zero" in lab.lower()
    assert "moving stub" in lab and "fake devices" in lab
