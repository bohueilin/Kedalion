"""F-08 joins recorded cells, admitted raw attempts and sealed human pilot labels."""

import json
import shutil

import pytest

from kedalion.bringup import data_card, pilot_freeze
from kedalion.bringup.gate1_sidecar import episode_meta, gate1_ticks
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.gates.episode_qa import write_sidecar
from tests.unit.bringup.test_data_card import sources
from tests.unit.bringup.test_gate1_sidecar import meta_fields, record
from tests.unit.bringup.test_pilot_freeze import root as root


def write(path, value):
    path.write_bytes(canonical_json_line(value))


def lines(path, values):
    path.write_bytes(b"".join(canonical_json_line(x) for x in values))


def digest(path):
    return sha256_hex(path.read_bytes())


@pytest.fixture
def archive(root, fake_bimanual, step_clock):
    session = sources(root)
    base, robot = record(root, fake_bimanual, step_clock)
    (session / "sidecar").mkdir()
    cells = {
        "cells": ["left", "right", "empty"],
        "source": "Synthetic operator worksheet",
        "episodes": {str(k): ("left" if k < 2 else "right") for k in range(12)},
    }
    meta_file = session / "session_metadata.json"
    write(meta_file, json.loads(meta_file.read_bytes()) | {"episode_cells": cells})
    ledger = []
    for k in range(12):
        raw = [r | {"episode_index": k, "tick": n} for n, r in enumerate(base)]
        raw_path = session / "sidecar" / f"episode_{k:06d}.jsonl"
        lines(raw_path, raw)
        ledger.append(
            {
                "episode_index": k,
                "verdict": "HOLD" if k in (1, 11) else "PASS",
                "sidecar_sha256": digest(raw_path),
                "findings": [{"id": "thermal.end"}] if k == 1 else [],
            }
        )
        if k == 11:
            continue  # No retained Gate 1 conversion for this saved episode.
        meta = episode_meta(raw, **meta_fields(robot, episode_index=k, session_id="s-fixture"))
        write_sidecar(
            session / "gate1" / f"episode_{k:06d}",
            gate1_ticks(raw, meta.fps, sorted(meta.cameras)),
            meta,
        )
    ledger.insert(0, ledger[0] | {"verdict": "HOLD"})
    lines(session / "gate1_ledger.jsonl", ledger)
    discarded = session / "sidecar/discarded"
    discarded.mkdir()
    for attempt in (1, 2):
        lines(
            discarded / f"episode_000000.attempt{attempt}.jsonl",
            [base[0] | {"phase": "record", "episode_index": 0, "tick": 0, "t_loop_start": attempt}],
        )
    write(root / "review.json", {str(k): "reject" if k == 0 else "keep" for k in range(11)})
    pilot_freeze.measure(root, session, root / "review.json", root / "pilot", "pilot-fixture")
    data_card.build(root, session, root / "card", "card-fixture")
    return session


def run(root, session, *extra):
    from kedalion.bringup.collection_selection import main

    return main(
        [
            "--root",
            str(root),
            "--session-dir",
            str(session),
            "--card-evidence",
            str(root / "card"),
            *map(str, extra),
        ]
    )


def test_actual_pilot_selections_join_to_saved_cells_and_unassigned_discards(root, archive, capsys):
    assert run(root, archive, "--pilot-evidence", root / "pilot") == 0
    result = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert result["session_id"] == "s-fixture"
    left = result["per_cell"]["left"]
    assert left["gate1"] == {
        "saved": 2,
        "kept": 1,
        "excluded": 1,
        "exclusion_reasons": {"HOLD": 1},
        "findings": {"thermal.end": 1},
    }
    assert left["review"] == {
        "keep": 1,
        "reject": 1,
        "unreviewed_saved": 0,
        "review_keep_and_gate1_pass": 0,
    }
    assert result["per_cell"]["right"]["review"] == {
        "keep": 9,
        "reject": 0,
        "unreviewed_saved": 1,
        "review_keep_and_gate1_pass": 9,
    }
    assert result["per_cell"]["empty"]["review"]["keep"] == 0
    assert result["episodes"][0]["review_label"] == "reject"
    assert result["episodes"][0]["gate1_verdict"] == "PASS"
    assert result["episodes"][1]["review_label"] == "keep"
    assert result["episodes"][-1]["review_label"] is None
    assert result["reviewer_rejection_reasons"] is None
    assert result["retained_attempts"] == {"saved": 12, "discarded": 2, "unassigned_discards": 2}
    assert all(r["cell"] is None for r in result["discarded"])
    assert left["retained_attempts_in_cell"] is None
    assert result["source_digests"]["pilot_sha256sums"] == digest(root / "pilot/SHA256SUMS")
    assert result["source_digests"]["card_sha256sums"] == digest(root / "card/SHA256SUMS")
    assert str(root) not in json.dumps(result)


def assignment(root, archive):
    discarded = sorted((archive / "sidecar/discarded").iterdir())
    rows = [
        {"file": path.name, "sha256": digest(path), "cell": cell}
        for path, cell in zip(discarded, ("empty", "right"), strict=True)
    ]
    data = {
        "schema_version": 1,
        "session_id": "s-fixture",
        "session_metadata_sha256": digest(archive / "session_metadata.json"),
        "source": "retained synthetic attempt worksheet",
        "assignments": rows,
    }
    path = root / "worksheet.json"
    write(path, data)
    return path


def test_owner_assigned_discarded_attempts_can_belong_to_an_otherwise_empty_cell(
    root, archive, capsys
):
    index = assignment(root, archive)
    assert run(root, archive, "--discard-cells", index) == 0
    r = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert r["retained_attempts"]["unassigned_discards"] == 0
    assert r["per_cell"]["empty"]["retained_attempts_in_cell"] == 1
    assert r["per_cell"]["left"]["retained_attempts_in_cell"] == 2
    assert r["per_cell"]["right"]["retained_attempts_in_cell"] == 11
    assert r["per_cell"]["left"]["review"] is None
    assert r["episodes"][0]["review_label"] is None
    assert r["source_digests"]["discard_cell_log_sha256"] == digest(index)


def test_legacy_missing_planned_cells_still_exposes_known_human_labels(root, archive, capsys):
    meta = archive / "session_metadata.json"
    data = json.loads(meta.read_bytes())
    del data["episode_cells"]
    write(meta, data)
    shutil.rmtree(root / "card")
    data_card.build(root, archive, root / "card", "card-fixture")
    assert run(root, archive, "--pilot-evidence", root / "pilot") == 0
    r = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert r["per_cell"] is None
    assert r["episodes"][0]["cell"] is None
    assert r["episodes"][0]["review_label"] == "reject"


@pytest.mark.parametrize(
    "damage,reason",
    [
        ("changed_metadata", "data card"),
        ("wrong_raw", "sidecar"),
        ("replaced_conversion", "conversion"),
        ("foreign_meta", "session"),
        ("extra_label", "review"),
        ("unbound_pilot", "pilot"),
        ("wrong_discard_digest", "digest"),
        ("unknown_cell", "cell"),
        ("duplicate_assignment", "duplicate"),
        ("phase_swap", "phase"),
        ("ledger_without_digest", "sidecar"),
        ("ignored_stray_attempt", "discard"),
    ],
)
def test_refuses_wrong_or_unbound_selection_evidence(root, archive, damage, reason, capsys):
    index = assignment(root, archive)
    pilot = root / "pilot"
    if damage == "changed_metadata":
        path = archive / "session_metadata.json"
        path.write_bytes(path.read_bytes() + b"\n")
    elif damage == "wrong_raw":
        file = archive / "sidecar/episode_000002.jsonl"
        file.write_bytes(file.read_bytes() + b"\n")
    elif damage == "replaced_conversion":
        file = archive / "gate1/episode_000002/ticks.jsonl"
        line = json.loads(file.read_bytes().splitlines()[0])
        line["q_follower_deg"]["left_shoulder_pan"] = 98.0
        file.write_bytes(
            canonical_json_line(line) + b"\n".join(file.read_bytes().splitlines()[1:]) + b"\n"
        )
        shutil.rmtree(pilot)
        pilot_freeze.measure(root, archive, root / "review.json", pilot, "pilot-fixture")
    elif damage in ("foreign_meta", "extra_label"):
        if damage == "foreign_meta":
            meta = archive / "gate1/episode_000003/meta.json"
            write(meta, json.loads(meta.read_bytes()) | {"session_id": "foreign"})
        else:
            path = root / "review.json"
            write(path, json.loads(path.read_bytes()) | {"999": "keep"})
        shutil.rmtree(pilot)
        pilot_freeze.measure(root, archive, root / "review.json", pilot, "pilot-fixture")
    elif damage == "unbound_pilot":
        (pilot / "review.json").write_text("{}")
    elif damage in ("wrong_discard_digest", "unknown_cell", "duplicate_assignment"):
        data = json.loads(index.read_bytes())
        if damage == "wrong_discard_digest":
            data["assignments"][0]["sha256"] = "d" * 64
        elif damage == "unknown_cell":
            data["assignments"][0]["cell"] = "north"
        else:
            data["assignments"].append(data["assignments"][0])
        write(index, data)
    elif damage == "phase_swap":
        file = archive / "sidecar/discarded/episode_000000.attempt1.jsonl"
        row = json.loads(file.read_bytes())
        write(file, row | {"phase": "reset"})
        index = assignment(root, archive)
    elif damage == "ledger_without_digest":
        ledger = archive / "gate1_ledger.jsonl"
        rows = [json.loads(line) for line in ledger.read_bytes().splitlines()]
        del rows[-1]["sidecar_sha256"]
        lines(ledger, rows)
        shutil.rmtree(root / "card")
        data_card.build(root, archive, root / "card", "card-fixture")
    elif damage == "ignored_stray_attempt":
        (archive / "sidecar/discarded" / "unindexed.jsonl").write_bytes(b"{}\n")
    assert run(root, archive, "--pilot-evidence", pilot, "--discard-cells", index) == 2
    assert reason in capsys.readouterr().err


def test_one_archive_cannot_count_a_saved_episode_as_a_discard(root, archive, capsys):
    saved = archive / "sidecar/episode_000000.jsonl"
    fake = archive / "sidecar/discarded/episode_000000.attempt3.jsonl"
    fake.write_bytes(saved.read_bytes())
    assert run(root, archive) == 2
    assert "both saved and discarded" in capsys.readouterr().err


@pytest.mark.parametrize(
    "name,category",
    [
        ("episode_000099.attempt1.jsonl", "unfinished"),
        ("episode_000099.jsonl", "outside_ledger"),
    ],
)
def test_unreconciled_record_file_is_visible_without_inventing_a_disposition(
    root, archive, capsys, name, category
):
    raw = json.loads((archive / "sidecar/episode_000000.jsonl").read_bytes().splitlines()[0])
    file = archive / "sidecar" / name
    write(file, raw | {"episode_index": 99})
    assert run(root, archive, "--discard-cells", assignment(root, archive)) == 0
    result = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert result["unreconciled"] == [{"file": name, "kind": category, "sha256": digest(file)}]
    assert result["per_cell"]["empty"]["retained_attempts_in_cell"] is None


def test_foreign_capture_interval_cannot_be_substituted_for_the_reviewed_episode(
    root, archive, capsys
):
    meta = archive / "gate1/episode_000001/meta.json"
    data = json.loads(meta.read_bytes())
    write(meta, data | {"t_start_s": data["t_start_s"] + 100, "t_end_s": data["t_end_s"] + 100})
    shutil.rmtree(root / "pilot")
    pilot_freeze.measure(root, archive, root / "review.json", root / "pilot", "pilot-fixture")
    assert run(root, archive, "--pilot-evidence", root / "pilot") == 2
    assert "interval" in capsys.readouterr().err
