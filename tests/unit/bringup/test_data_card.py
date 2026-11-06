"""Task 7.52 reports only recorded session facts and latest ledger verdicts."""

import json
import shutil
from pathlib import Path

import pytest

from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import canonical_json_line, sha256_hex

ROOT = Path(__file__).resolve().parents[3]


def sources(tmp_path):
    session = tmp_path / "session"
    session.mkdir()
    metadata = dict(
        session_id="s-fixture",
        dataset_repo_id="fixture/task1",
        placement_box={
            "frame": "table-board",
            "x_m": [-0.1, 0.1],
            "y_m": [0.1, 0.2],
            "source": "overhead observation",
        },
        yaw_range_deg=[-10.0, 10.0],
        lighting=[{"id": "light-1", "lux": 500.0, "instrument": "meter-fixture"}],
        distractors=[],
        operator="Fixture Operator",
        calibration_hash="a" * 64,
        camera_calibration_ids={"left": "camera-cal-1"},
    )
    (session / "session_metadata.json").write_bytes(canonical_json_line(metadata))
    entries = [
        dict(episode_index=0, verdict="HOLD"),
        dict(episode_index=1, verdict="HOLD"),
        dict(episode_index=0, verdict="PASS"),
    ]
    (session / "gate1_ledger.jsonl").write_bytes(b"".join(canonical_json_line(e) for e in entries))
    locks = {
        "left": {
            "written": {"exposure_time_absolute": 100, "white_balance_temperature": 4500},
            "readback": {"exposure_time_absolute": 100, "white_balance_temperature": 4500},
            "illuminance_step_ratio": 2.0,
            "image_step_ratio": 2.0,
        }
    }
    (session / "photometric_lock.json").write_bytes(
        canonical_json_line(dict(session_id="s-fixture", locks=locks))
    )
    return session


def test_data_card_latest_counts_and_sources_are_bound(tmp_path):
    from kedalion.bringup.data_card import build

    session = sources(tmp_path)
    tool = tmp_path / "tools/verify_bundle.py"
    tool.parent.mkdir()
    shutil.copy(ROOT / "tools/verify_bundle.py", tool)
    record, _, card = build(tmp_path, session, tmp_path / "card", "card-1")
    assert record.outcome == "RECORDED"
    assert card["completeness"] == "COMPLETE"
    assert card["counts"] == {"saved": 2, "admitted": 1, "quarantined": 1}
    assert card["admitted_episodes"] == [0]
    assert card["metadata"]["operator"] == "Fixture Operator"
    assert card["photometric"]["locks"]["left"]["readback"]["white_balance_temperature"] == 4500
    assert card["sources"]["session_metadata.json"] == sha256_hex(
        (session / "session_metadata.json").read_bytes()
    )
    assert verify_bundle(tmp_path / "card") == []
    assert "saved: 2" in (tmp_path / "card/data_card.md").read_text()


def test_missing_metadata_is_unverified_and_sealed_as_incomplete(tmp_path):
    from kedalion.bringup.data_card import build, card_report

    session = sources(tmp_path)
    metadata = json.loads((session / "session_metadata.json").read_bytes())
    del metadata["lighting"]
    (session / "session_metadata.json").write_bytes(canonical_json_line(metadata))
    card = card_report(session)
    assert card["unverified"] == ["metadata.lighting"]
    assert "lighting" not in card["metadata"]
    tool = tmp_path / "tools/verify_bundle.py"
    tool.parent.mkdir()
    shutil.copy(ROOT / "tools/verify_bundle.py", tool)
    record, _, sealed = build(tmp_path, session, tmp_path / "card", "card-1")
    assert record.outcome == "RECORDED"
    assert sealed["completeness"] == "INCOMPLETE"
    assert sealed["unverified"] == ["metadata.lighting"]
    assert "lighting" not in sealed["metadata"]
    assert "INCOMPLETE" in (tmp_path / "card/data_card.md").read_text()
    assert verify_bundle(tmp_path / "card") == []


def test_metadata_digest_changes_and_session_mismatch_refuses(tmp_path):
    from kedalion.bringup.data_card import card_report

    session = sources(tmp_path)
    first = card_report(session)
    path = session / "session_metadata.json"
    metadata = json.loads(path.read_bytes())
    metadata["operator"] = "Second Fixture Operator"
    path.write_bytes(canonical_json_line(metadata))
    second = card_report(session)
    assert first["sources"]["session_metadata.json"] != second["sources"]["session_metadata.json"]
    metadata["session_id"] = "different"
    path.write_bytes(canonical_json_line(metadata))
    with pytest.raises(ValueError, match="session"):
        card_report(session)


@pytest.mark.parametrize(
    "field,value",
    [
        ("placement_box", {}),
        ("yaw_range_deg", []),
        ("lighting", [{"id": "lamp", "lux": None, "instrument": ""}]),
        ("camera_calibration_ids", {"left": ""}),
    ],
)
def test_incomplete_measurements_stay_unverified(tmp_path, field, value):
    from kedalion.bringup.data_card import card_report

    session = sources(tmp_path)
    path = session / "session_metadata.json"
    data = json.loads(path.read_bytes())
    data[field] = value
    path.write_bytes(canonical_json_line(data))
    assert f"metadata.{field}" in card_report(session)["unverified"]


def test_auto_mode_controls_do_not_stand_in_for_measured_exposure_wb(tmp_path):
    from kedalion.bringup.data_card import card_report

    session = sources(tmp_path)
    path = session / "photometric_lock.json"
    value = json.loads(path.read_bytes())
    value["locks"]["left"]["written"] = {
        "Auto Exposure Mode": 1,
        "White Balance temperature,Auto": 0,
    }
    value["locks"]["left"]["readback"] = dict(value["locks"]["left"]["written"])
    path.write_bytes(canonical_json_line(value))
    assert card_report(session)["unverified"] == ["photometric.locks.left"]


@pytest.mark.parametrize(
    "name,value", [("session_metadata.json", []), ("photometric_lock.json", [])]
)
def test_malformed_source_objects_refuse(tmp_path, name, value):
    from kedalion.bringup.data_card import card_report

    session = sources(tmp_path)
    (session / name).write_bytes(canonical_json_line(value))
    with pytest.raises(ValueError, match="objects"):
        card_report(session)


@pytest.mark.parametrize("absent", [True, False])
def test_missing_session_identity_is_named_unverified_not_a_conflict(tmp_path, absent):
    from kedalion.bringup.data_card import build

    session = sources(tmp_path)
    path = session / "session_metadata.json"
    metadata = json.loads(path.read_bytes())
    if absent:
        del metadata["session_id"]
    else:
        metadata["session_id"] = "TBD-measure"
    path.write_bytes(canonical_json_line(metadata))
    tool = tmp_path / "tools/verify_bundle.py"
    tool.parent.mkdir()
    shutil.copy(ROOT / "tools/verify_bundle.py", tool)
    record, _, card = build(tmp_path, session, tmp_path / "card", "card-1")
    assert record.outcome == "RECORDED"
    assert card["completeness"] == "INCOMPLETE"
    assert card["unverified"] == ["metadata.session_id"]
    assert card["metadata"] == metadata
    assert card["photometric"]["session_id"] == "s-fixture"
    assert verify_bundle(tmp_path / "card") == []
