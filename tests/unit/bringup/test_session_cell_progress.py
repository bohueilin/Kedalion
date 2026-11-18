"""Closed sessions can restart local episode numbering and withdraw prior admissions."""

import json
from pathlib import Path

import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex

ROOT = Path(__file__).resolve().parents[3]


def put(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical_json_line(obj))
    return sha256_hex(path.read_bytes())


def sources(tmp, session_id, cells):
    folder = tmp / session_id
    plan = {"schema_id": "kedalion.task1-cell-plan.v1", "cells": cells, "session_id": session_id}
    plan_pin = put(folder / "plan.json", plan)
    photo = put(folder / "photometric_lock.json", {"session_id": session_id, "locks": {}})
    entries = []
    for i, verdict in [(0, "PASS"), (1, "PASS"), (0, "HOLD")]:
        sidecar = put(
            folder / "sidecar" / f"episode_{i:06d}.jsonl", {"session": session_id, "tick": i}
        )
        entries.append(
            {
                "session_id": session_id,
                "episode_index": i,
                "verdict": verdict,
                "sidecar_sha256": sidecar,
            }
        )
    ledger = folder / "gate1_ledger.jsonl"
    ledger.write_bytes(b"".join(map(canonical_json_line, entries)))
    meta = put(
        folder / "session_metadata.json",
        {
            "session_id": session_id,
            "episode_cells": {
                "cells": cells,
                "episodes": {"0": cells[0], "1": cells[1]},
                "source": "synthetic independent worksheet",
                "plan_sha256": plan_pin,
            },
        },
    )
    return {
        "directory": session_id,
        "cell_plan": f"{session_id}/plan.json",
        "session_id": session_id,
        "sha256": {
            "plan": plan_pin,
            "session_metadata.json": meta,
            "gate1_ledger.jsonl": sha256_hex(ledger.read_bytes()),
            "photometric_lock.json": photo,
        },
    }


def invoke(tmp, entries, capsys, pin=None):
    from kedalion.bringup.session_cell_progress import main

    path = tmp / "index.json"
    expected = put(
        path, {"schema_id": "kedalion.session-cell-progress-inputs.v1", "sessions": entries}
    )
    rc = main(["--inputs", str(path), "--sha256", pin or expected, "--root", str(ROOT)])
    out = capsys.readouterr()
    return rc, json.loads(out.out) if rc == 0 else out.err


def test_separate_sessions_reusing_episode_numbers_and_cell_labels(tmp_path, capsys):
    cells = [f"cell-{i}" for i in range(10)]
    a = sources(tmp_path, "session-a", cells)
    b = sources(tmp_path, "session-b", [*cells[:-1], "other-placement"])
    rc, report = invoke(tmp_path, [a, b], capsys)
    assert rc == 0 and report["scope"] == "CLOSED_SESSION_COLLECTION_PROGRESS"
    assert "training_episode_ids" not in report
    assert report["cross_session_cell_equivalence"] == "UNVERIFIED"
    for row, source in zip(report["sessions"], [a, b], strict=True):
        assert row["session_id"] == source["session_id"]
        assert row["sha256"] == source["sha256"]
        assert row["saved"] == 2 and row["latest_pass"] == 1
        assert row["per_cell"]["cell-0"] == {"saved_ids": [0], "pass_ids": [], "shortfall": 10}
        assert row["per_cell"]["cell-1"] == {"saved_ids": [1], "pass_ids": [1], "shortfall": 9}
    assert "other-placement" not in report["sessions"][0]["per_cell"]
    assert report["sessions"][1]["per_cell"]["other-placement"]["saved_ids"] == []


@pytest.mark.parametrize(
    "case",
    [
        "duplicate",
        "tampered",
        "wrong_pin",
        "raw_changed",
        "foreign",
        "missing_raw_pin",
        "no_sheet",
        "unlinked_plan",
        "linked",
        "no_session_source",
        "blank",
        "empty_list",
    ],
)
def test_refuses_incomplete_or_changed_originals(tmp_path, capsys, case):
    a = sources(tmp_path, "alpha", [f"cell-{i}" for i in range(10)])
    folder = tmp_path / a["directory"]
    batch = [a]
    if case == "duplicate":
        batch *= 2
    elif case == "tampered":
        (folder / "session_metadata.json").write_bytes(b"{}")
    elif case == "foreign":
        a["session_id"] = "other"
    elif case == "raw_changed":
        (folder / "sidecar/episode_000000.jsonl").write_bytes(b"changed")
    elif case == "empty_list":
        batch = []
    elif case == "blank":
        a["session_id"] = " "
    elif case in ("missing_raw_pin", "no_session_source"):
        path = folder / "gate1_ledger.jsonl"
        rows = [json.loads(x) for x in path.read_bytes().splitlines()]
        rows[-1].pop("sidecar_sha256" if case == "missing_raw_pin" else "session_id")
        path.write_bytes(b"".join(map(canonical_json_line, rows)))
        a["sha256"][path.name] = sha256_hex(path.read_bytes())
    elif case in ("no_sheet", "unlinked_plan"):
        path = folder / "session_metadata.json"
        m = json.loads(path.read_bytes())
        if case == "no_sheet":
            m.pop("episode_cells")
        else:
            m["episode_cells"]["plan_sha256"] = "b" * 64
        a["sha256"][path.name] = put(path, m)
    elif case == "linked":
        p = folder / "sidecar/episode_000000.jsonl"
        other = p.with_suffix(".other")
        p.rename(other)
        p.symlink_to(other)
    rc, msg = invoke(tmp_path, batch, capsys, "0" * 64 if case == "wrong_pin" else None)
    assert rc == 2 and "refused" in msg


def test_a_closed_session_with_no_pass_still_reports_saved_episodes(tmp_path, capsys):
    entry = sources(tmp_path, "s-zero", [f"cell-{i}" for i in range(10)])
    path = tmp_path / "s-zero/gate1_ledger.jsonl"
    rows = [json.loads(x) for x in path.read_bytes().splitlines()]
    rows.append(rows[1] | {"verdict": "HOLD"})
    path.write_bytes(b"".join(map(canonical_json_line, rows)))
    entry["sha256"][path.name] = sha256_hex(path.read_bytes())
    rc, report = invoke(tmp_path, [entry], capsys)
    assert rc == 0
    (row,) = report["sessions"]
    assert row["latest_pass"] == 0 and row["saved"] == 2
    assert all(c["shortfall"] == 10 for c in row["per_cell"].values())
