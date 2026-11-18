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


CELLS = {
    "source": "operator cell log fixture",
    "cells": ["c1", "c2", "c3"],
    "episodes": {"0": "c1", "1": "c2"},
}


def with_cells(session, cells, ledger=None):
    path = session / "session_metadata.json"
    metadata = json.loads(path.read_bytes())
    metadata["episode_cells"] = cells
    path.write_bytes(canonical_json_line(metadata))
    if ledger is not None:
        (session / "gate1_ledger.jsonl").write_bytes(
            b"".join(canonical_json_line(e) for e in ledger)
        )


def test_cells_absent_are_labelled_unavailable_not_zero(tmp_path):
    from kedalion.bringup.data_card import card_report

    card = card_report(sources(tmp_path))
    assert card["cells"]["status"] == "UNAVAILABLE"
    assert "episode_cells" in card["cells"]["reason"]
    assert "per_cell" not in card["cells"]
    assert card["cells"]["attempts"].startswith("UNAVAILABLE")
    assert card["cells"]["reviewer_exclusions"].startswith("UNAVAILABLE")
    assert card["completeness"] == "COMPLETE"


def test_per_cell_counts_use_latest_verdict_and_keep_real_zeros(tmp_path):
    from kedalion.bringup.data_card import card_report

    session = sources(tmp_path)
    ledger = [
        dict(episode_index=0, verdict="HOLD", findings=[{"id": "thermal"}]),
        dict(episode_index=1, verdict="HOLD", findings=[{"id": "frame_age"}, {"id": "jump"}]),
        dict(episode_index=0, verdict="PASS", findings=[]),
        dict(episode_index=1, verdict="HOLD", findings=[{"id": "frame_age"}]),
    ]
    with_cells(session, CELLS, ledger)
    cells = card_report(session)["cells"]
    assert cells["status"] == "RECORDED"
    assert cells["source"] == "operator cell log fixture"
    assert cells["per_cell"] == {
        "c1": {"saved": 1, "kept": 1, "excluded": 0, "exclusion_reasons": {}, "findings": {}},
        "c2": {
            "saved": 1,
            "kept": 0,
            "excluded": 1,
            "exclusion_reasons": {"HOLD": 1},
            "findings": {"frame_age": 1},
        },
        "c3": {"saved": 0, "kept": 0, "excluded": 0, "exclusion_reasons": {}, "findings": {}},
    }
    assert cells["attempts"].startswith("UNAVAILABLE")


def test_excluded_row_without_findings_names_that_reason_as_unavailable(tmp_path):
    from kedalion.bringup.data_card import card_report

    session = sources(tmp_path)
    with_cells(session, CELLS)
    c2 = card_report(session)["cells"]["per_cell"]["c2"]
    assert c2["exclusion_reasons"] == {"HOLD": 1}
    assert c2["findings"] == {"UNAVAILABLE": 1}


@pytest.mark.parametrize(
    "cells",
    [
        {k: v for k, v in CELLS.items() if k != "source"},
        CELLS | {"source": "TBD-measure"},
        CELLS | {"cells": ["c1", "c1", "c2"]},
        CELLS | {"episodes": {"0": "c1"}},
        CELLS | {"episodes": {"0": "c1", "1": "c2", "2": "c3"}},
        CELLS | {"episodes": {"00": "c1", "1": "c2"}},
        CELLS | {"episodes": {"0": "c9", "1": "c2"}},
        "TBD-measure",
    ],
)
def test_bad_cell_provenance_is_unavailable_and_unverified(tmp_path, cells):
    from kedalion.bringup.data_card import card_report

    session = sources(tmp_path)
    with_cells(session, cells)
    card = card_report(session)
    assert card["cells"]["status"] == "UNAVAILABLE"
    assert "per_cell" not in card["cells"]
    assert "metadata.episode_cells" in card["unverified"]
    assert card["completeness"] == "INCOMPLETE"


def test_duplicate_episode_cell_keys_refuse(tmp_path):
    from kedalion.bringup.data_card import card_report

    session = sources(tmp_path)
    path = session / "session_metadata.json"
    text = path.read_text().rstrip("\n")
    duplicate = (
        ',"episode_cells":{"cells":["c1","c2"],'
        '"episodes":{"0":"c1","0":"c2","1":"c2"},"source":"log"}}'
    )
    path.write_text(text[:-1] + duplicate + "\n")
    with pytest.raises(ValueError, match="duplicate"):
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


@pytest.mark.parametrize("sidecar", [None, b"from another session"])
def test_data_card_refuses_unavailable_or_different_ledger_source(tmp_path, sidecar):
    from kedalion.bringup.data_card import card_report

    session = sources(tmp_path)
    with_cells(
        session,
        CELLS,
        [
            dict(episode_index=0, verdict="PASS", sidecar_sha256=sha256_hex(b"local observation")),
            dict(episode_index=1, verdict="PASS"),
        ],
    )
    if sidecar is not None:
        folder = session / "sidecar"
        folder.mkdir()
        (folder / "episode_000000.jsonl").write_bytes(sidecar)
    with pytest.raises(ValueError, match="sidecar"):
        card_report(session)


@pytest.mark.parametrize("label", ["UNAVAILABLE", "UNAVAILABLE: session log missing"])
def test_cell_assignment_with_unavailable_source_stays_unverified(tmp_path, label):
    from kedalion.bringup.data_card import card_report

    session = sources(tmp_path)
    with_cells(session, CELLS | {"source": label})
    card = card_report(session)
    assert card["cells"]["status"] == "UNAVAILABLE"
    assert "metadata.episode_cells" in card["unverified"]
    assert "per_cell" not in card["cells"]


@pytest.mark.parametrize("findings", [[{"id": "thermal"}, 7], {"id": "thermal"}])
def test_malformed_findings_in_latest_verdict_refuse_counts(tmp_path, findings):
    from kedalion.bringup.data_card import card_report

    session = sources(tmp_path)
    latest = [
        dict(episode_index=0, verdict="PASS"),
        dict(episode_index=1, verdict="HOLD", findings=findings),
    ]
    with_cells(session, CELLS, latest)
    with pytest.raises(ValueError, match="findings"):
        card_report(session)


def test_foreign_session_ledger_refuses_even_when_other_ids_agree(tmp_path):
    from kedalion.bringup.data_card import card_report

    session = sources(tmp_path)
    ledger = [dict(episode_index=k, verdict="PASS", session_id="another") for k in (0, 1)]
    with_cells(session, CELLS, ledger)
    with pytest.raises(ValueError, match="session"):
        card_report(session)


def test_assignment_refuses_episode_alias_alongside_canonical_id(tmp_path):
    from kedalion.bringup.data_card import card_report

    session = sources(tmp_path)
    with_cells(session, CELLS | {"episodes": {"0": "c1", "00": "c2", "1": "c2"}})
    card = card_report(session)
    assert card["cells"]["status"] == "UNAVAILABLE"
    assert "per_cell" not in card["cells"]


def test_documented_cell_assignment_through_producer_with_withdrawn_pass(tmp_path):
    import re

    from kedalion.bringup.data_card import build

    protocol = (ROOT / "docs/protocols/data-card.md").read_text()
    example = next(
        (
            obj["episode_cells"]
            for block in re.findall(r"```json\n(.*?)\n```", protocol, re.S)
            if "episode_cells" in (obj := json.loads(block))
        ),
        None,
    )
    assert example is not None
    session = sources(tmp_path)
    folder = session / "sidecar"
    folder.mkdir()
    data = b'{"tick":0}\n'
    (folder / "episode_000000.jsonl").write_bytes(data)
    with_cells(
        session,
        example,
        [
            dict(episode_index=0, verdict="PASS"),
            dict(episode_index=1, verdict="PASS"),
            dict(
                episode_index=0,
                verdict="HOLD",
                findings=[{"id": "camera.age"}],
                sidecar_sha256=sha256_hex(data),
            ),
        ],
    )
    tool = tmp_path / "tools/verify_bundle.py"
    tool.parent.mkdir()
    shutil.copy(ROOT / "tools/verify_bundle.py", tool)
    record, _, card = build(tmp_path, session, tmp_path / "card", "demo-card")
    assert record.outcome == "RECORDED"
    assert card["admitted_episodes"] == [1]
    cells = card["cells"]["per_cell"]
    withdrawn = cells[example["episodes"]["0"]]
    assert (withdrawn["kept"], withdrawn["excluded"]) == (0, 1)
    assert withdrawn["findings"] == {"camera.age": 1}
    assert cells[example["cells"][2]]["saved"] == 0
    assert card["cells"]["attempts"].startswith("UNAVAILABLE")


@pytest.mark.parametrize(
    "name", ["gate1_ledger.jsonl", "session_metadata.json", "photometric_lock.json"]
)
def test_sealed_sources_are_the_exact_bytes_used_to_compute_the_data_card(
    tmp_path, monkeypatch, name
):
    from kedalion.bringup import data_card

    session = sources(tmp_path)
    original = (session / name).read_bytes()
    seal = data_card.seal_measurement
    tool = tmp_path / "tools/verify_bundle.py"
    tool.parent.mkdir()
    shutil.copy(ROOT / "tools/verify_bundle.py", tool)

    def change_original_after_projection(*args, **kwargs):
        if name == "gate1_ledger.jsonl":
            amended = original + canonical_json_line({"episode_index": 0, "verdict": "HOLD"})
        elif name == "session_metadata.json":
            amended = canonical_json_line(json.loads(original) | {"operator": "later entry"})
        else:
            amended = canonical_json_line(json.loads(original) | {"locks": {}})
        (session / name).write_bytes(amended)
        return seal(*args, **kwargs)

    monkeypatch.setattr(data_card, "seal_measurement", change_original_after_projection)
    archive = tmp_path / "card"
    record, _, report = data_card.build(tmp_path, session, archive, "snapshot-1")
    assert record.outcome == "RECORDED"
    assert original != (session / name).read_bytes()
    assert (archive / name).read_bytes() == original
    assert sha256_hex(original) == report["sources"][name]
    assert report["admitted_episodes"] == [0]
    assert verify_bundle(archive) == []
