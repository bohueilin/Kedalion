"""Multi-session report-only episode identity on generated closed-session archives."""

import json

import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from tests.unit.bringup.test_session_cell_progress import ROOT, put, sources


def archive(tmp, session):
    cells = [f"position-{i}" for i in range(10)]
    entry = sources(tmp, session, cells)
    folder = tmp / session
    pins = entry["sha256"]
    # The same cell name refers to a different physical placement in each generated worksheet.
    plan = json.loads((folder / "plan.json").read_bytes())
    plan["worksheet_definition"] = {cells[1]: f"generated placement for {session}"}
    pins["plan"] = put(folder / "plan.json", plan)
    metadata_file = folder / "session_metadata.json"
    metadata = json.loads(metadata_file.read_bytes())
    metadata["episode_cells"]["plan_sha256"] = pins["plan"]
    metadata["calibration_hash"] = sha256_hex(f"generated rig for {session}".encode())
    metadata["camera_calibration_ids"] = {"overhead": f"generated-cal-{session}"}
    pins[metadata_file.name] = put(metadata_file, metadata)
    photo_file = folder / "photometric_lock.json"
    pins[photo_file.name] = put(
        photo_file,
        {"session_id": session, "locks": {"overhead": {"written": {}, "readback": {}}}},
    )
    put(folder / "sidecar/episode_000002.jsonl", {"generated_finalized": True})
    return entry


def manifest(tmp, entries):
    path = tmp / "manifest.json"
    pin = put(path, {"schema_id": "kedalion.session-cell-progress-inputs.v1", "sessions": entries})
    return path, pin


def run(tmp, entries):
    from kedalion.bringup.cohort_source_map import source_map

    return source_map(*manifest(tmp, entries), root=ROOT)


def _source(row):
    return row["session_id"], row["original_episode_index"]


def test_session_qualified_rows_with_withdrawn_pass_changed_plan_and_orphan(tmp_path):
    a, b = [archive(tmp_path, name) for name in ("source-a", "source-b")]
    report = run(tmp_path, [b, a])
    assert report["scope"] == "COHORT_DESIGN_REVIEW_ONLY"
    assert report["normalization"] == "UNFITTED_NO_TRAINING_SPLIT"
    assert report["cross_session_cell_equivalence"] == "UNVERIFIED"
    assert report["by_latest_verdict"] == {"HOLD": 2, "PASS": 2, "UNKNOWN": 2}
    rows = report["episodes"]
    assert [_source(row) for row in rows] == [
        (session, index) for session in ("source-a", "source-b") for index in range(3)
    ]
    assert [row["review_index"] for row in rows] == [None, 0, None, None, 1, None]
    for session, entries in [(a, rows[:3]), (b, rows[3:])]:
        original = tmp_path / session["directory"]
        held, kept, interrupted = entries
        assert held["latest_verdict"] == "HOLD" and held["previously_passed"] is True
        assert kept["latest_verdict"] == "PASS" and kept["cell"]["label"] == "position-1"
        assert kept["cell"]["plan_sha256"] == session["sha256"]["plan"]
        assert kept["cell"]["session_id"] == session["session_id"]
        assert kept["sidecar_sha256"] == sha256_hex(
            (original / "sidecar/episode_000001.jsonl").read_bytes()
        )
        assert interrupted["latest_verdict"] == "UNKNOWN" and interrupted["cell"] is None
        assert interrupted["previously_passed"] is None
        facts = report["sessions"][session["session_id"]]
        assert facts["sha256"] == session["sha256"]
        assert facts["recorded_calibration_hash"] == sha256_hex(
            f"generated rig for {session['session_id']}".encode()
        )
        assert facts["recorded_camera_calibration_ids"] == {
            "overhead": f"generated-cal-{session['session_id']}"
        }
        assert facts["recorded_camera_locks"] == {"overhead": {"written": {}, "readback": {}}}
    assert rows[1]["cell"] != rows[4]["cell"]
    assert report["episodes"] == run(tmp_path, [a, b])["episodes"]


def test_archived_change_requires_new_manifest_and_mapping(tmp_path):
    entry = archive(tmp_path, "source-a")
    assert run(tmp_path, [entry])["episodes"][1]["review_index"] == 0
    path = tmp_path / "source-a/gate1_ledger.jsonl"
    last = json.loads(path.read_bytes().splitlines()[1]) | {"verdict": "HOLD"}
    with path.open("ab") as file:
        file.write(canonical_json_line(last))
    with pytest.raises(ValueError, match="digest differs"):
        run(tmp_path, [entry])
    entry["sha256"][path.name] = sha256_hex(path.read_bytes())
    report = run(tmp_path, [entry])
    assert all(row["review_index"] is None for row in report["episodes"])
    assert report["episodes"][1]["previously_passed"] is True


def test_missing_calibration_and_camera_facts_remain_missing(tmp_path):
    entry = sources(tmp_path, "source-a", [f"cell-{i}" for i in range(10)])
    report = run(tmp_path, [entry])
    facts = report["sessions"]["source-a"]
    assert facts["recorded_calibration_hash"] is None
    assert facts["recorded_camera_calibration_ids"] is None
    assert facts["recorded_camera_locks"] == {}


def test_cli_returns_no_report_when_sidecar_of_excluded_source_changes(tmp_path, capsys):
    from kedalion.bringup.cohort_source_map import main

    entry = archive(tmp_path, "source-a")
    path, pin = manifest(tmp_path, [entry])
    args = ["--inputs", str(path), "--sha256", pin, "--root", str(ROOT)]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["inputs_sha256"] == pin
    (tmp_path / "source-a/sidecar/episode_000000.jsonl").write_text("changed")
    assert main(args) == 2
    refused = capsys.readouterr()
    assert refused.out == "" and "sidecar differs" in refused.err
