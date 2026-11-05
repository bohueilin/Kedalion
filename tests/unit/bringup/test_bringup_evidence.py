import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup.evidence import record_measurement, run_verifier, seal_measurement

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def root(tmp_path):
    (tmp_path / "tools").mkdir()
    shutil.copy(REPO / "tools/verify_bundle.py", tmp_path / "tools/verify_bundle.py")
    return tmp_path


def test_seal_then_record_passes(root, tmp_path_factory):
    evidence = tmp_path_factory.mktemp("archive") / "week0-storage-1"
    digest = seal_measurement(evidence, {"storage.json": {"free_gb": 412.5}})
    assert len(digest) == 64
    assert (evidence / "storage.json").read_bytes() == b'{"free_gb":412.5}\n'
    assert run_verifier(root, evidence) == 0
    record, path = record_measurement(
        root,
        evidence,
        criterion="week0-02-storage-free-space",
        threshold=100.0,
        unit="GB",
        label="doc-stated design D-18",
        measured_value=412.5,
        comparator=">=",
        run_id="week0-storage-1",
    )
    assert record.outcome == "PASS"
    assert json.loads(path.read_bytes())["sha256sums_digest"] == digest


def test_attachments_are_copied_and_covered(root, tmp_path_factory):
    photo = tmp_path_factory.mktemp("photos") / "scale.jpg"
    photo.write_bytes(b"\xff\xd8 not really a jpeg")
    evidence = tmp_path_factory.mktemp("archive") / "week0-mass-1"
    seal_measurement(evidence, {"measurement.json": {"mass_g": 41.2}}, {"scale.jpg": photo})
    assert (evidence / "scale.jpg").read_bytes() == photo.read_bytes()
    assert "scale.jpg" in (evidence / "SHA256SUMS").read_text()
    assert run_verifier(root, evidence) == 0


def test_seal_refuses_existing_directory(tmp_path):
    with pytest.raises(FileExistsError):
        seal_measurement(tmp_path, {"x.json": {}})


def test_record_can_be_written_into_a_session_bundle(root, tmp_path_factory):
    evidence = tmp_path_factory.mktemp("archive") / "s2"
    seal_measurement(evidence, {"estop_result.json": {"failed": []}})
    session = tmp_path_factory.mktemp("session")
    record, path = record_measurement(
        root,
        evidence,
        write_to=session,
        criterion="S2-01-estop-session",
        threshold=0.0,
        unit="failed checks",
        label="computed appendix Table 8a S2",
        measured_value=0.0,
        comparator="==",
        run_id="sess-1",
        supervising_human="R. Roe",
    )
    assert path == session / "exit" / "S2-01-estop-session.json"
    assert record.outcome == "PASS"
