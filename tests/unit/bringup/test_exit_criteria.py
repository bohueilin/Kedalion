import json

import pytest
from pydantic import ValidationError

from kedalion.exit_criteria import (
    ExitRecord,
    exit_record_path,
    load_exit_record,
    sha256sums_digest,
    write_exit_record,
)

DIGEST = "a" * 64


def make(**overrides):
    fields = {
        "criterion": "week0-02-storage-free-space",
        "threshold": 100.0,
        "unit": "GB",
        "label": "doc-stated design D-18",
        "measured_value": 412.5,
        "run_id": "week0-storage-1",
        "sha256sums_digest": DIGEST,
        "verifier_exit_code": 0,
        "comparator": ">=",
    }
    fields.update(overrides)
    return ExitRecord(**fields)


def test_outcome_pass_fail_recorded_invalid():
    assert make().outcome == "PASS"
    assert make(measured_value=9.9).outcome == "FAIL"
    assert (
        make(threshold="TBD-measure", label="TBD-measure", comparator="record").outcome
        == "RECORDED"
    )
    assert make(verifier_exit_code=1).outcome == "INVALID_EVIDENCE"
    assert make(comparator="==", threshold=0.0, measured_value=0.0).outcome == "PASS"
    assert make(comparator="<=", threshold=100.0, measured_value=100.5).outcome == "FAIL"


def test_rejects_bad_ids_labels_and_tbd_mismatch():
    with pytest.raises(ValidationError):
        make(criterion="week0-2-storage")
    with pytest.raises(ValidationError):
        make(label="guess")
    with pytest.raises(ValidationError, match="appear together"):
        make(threshold="TBD-measure", comparator="record")
    with pytest.raises(ValidationError, match="comparator 'record'"):
        make(threshold="TBD-measure", label="TBD-measure", comparator=">=")


def test_hardware_rows_need_supervising_human():
    with pytest.raises(ValidationError, match="supervising human"):
        make(criterion="S2-01-estop-session")
    assert make(criterion="S2-01-estop-session", supervising_human="R. Roe").outcome == "PASS"
    assert make(criterion="8e-row1-01-physical-estop", supervising_human="R. Roe").outcome == "PASS"


def test_write_round_trips_and_a_pass_is_final(tmp_path):
    record = make(recorded_at_utc="2026-11-20T10:00:00Z")
    path = write_exit_record(tmp_path, record)
    assert path == exit_record_path(tmp_path, "week0-02-storage-free-space")
    assert path.read_bytes().endswith(b"}\n")
    assert json.loads(path.read_bytes())["outcome"] == "PASS"
    assert load_exit_record(path) == record
    with pytest.raises(FileExistsError, match="already PASS"):
        write_exit_record(tmp_path, record)


def test_failed_record_is_superseded_not_deleted(tmp_path):
    write_exit_record(tmp_path, make(measured_value=9.9))
    write_exit_record(tmp_path, make(measured_value=8.0))
    path = write_exit_record(tmp_path, make())
    assert load_exit_record(path).outcome == "PASS"
    kept = sorted(p.name for p in (tmp_path / "exit" / "superseded").iterdir())
    assert kept == ["week0-02-storage-free-space--1.json", "week0-02-storage-free-space--2.json"]


def test_load_rejects_edited_outcome(tmp_path):
    path = write_exit_record(tmp_path, make(measured_value=1.0))
    data = json.loads(path.read_bytes())
    data["outcome"] = "PASS"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="stored outcome 'PASS' != derived 'FAIL'"):
        load_exit_record(path)


def test_sha256sums_digest(tmp_path):
    (tmp_path / "SHA256SUMS").write_bytes(b"")
    assert sha256sums_digest(tmp_path) == (
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    )


def test_optional_measurements_preserve_legacy_bytes_and_round_trip_residual_groups(tmp_path):
    old = make()
    assert "measurements" not in old.model_dump(mode="json")
    residuals = {"fit_residuals_mm": [1.0, 2.0, 3.0], "validation_residuals_mm": [4.0, 5.0, 6.0]}
    record = make(measurements=residuals)
    path = write_exit_record(tmp_path, record)
    assert json.loads(path.read_bytes())["measurements"] == residuals
    assert load_exit_record(path).measurements == residuals
    with pytest.raises(ValidationError):
        make(measurements={"fit_residuals_mm": [float("nan")]})
