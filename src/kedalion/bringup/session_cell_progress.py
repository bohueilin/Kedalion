"""Review Task 1 collection progress independently for each closed recording session."""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

import yaml

from kedalion.bringup.admission import latest_ledger_entries
from kedalion.bringup.data_card import FILES, _cells
from kedalion.bringup.training_view import _open, _read
from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads


def _relative(parent, location):
    path = Path(location)
    if not path.parts or path.is_absolute() or ".." in path.parts:
        raise ValueError("expected an archive path relative to the input manifest")
    return parent / path


def _pinned(path, expected):
    raw = _read(path)
    if sha256_hex(raw) != expected:
        raise ValueError(f"source digest differs: {path.name}")
    return raw


def _session(parent, entry, planned, minimum):
    pins, session = entry["sha256"], entry["session_id"]
    if not isinstance(session, str) or not session.strip() or session.strip() == "TBD-measure":
        raise ValueError("expected an original session ID")
    if set(pins) != {"plan", *FILES}:
        raise ValueError("incomplete source pins")
    folder = _relative(parent, entry["directory"])
    sources = {name: _pinned(folder / name, pins[name]) for name in FILES}
    plan = strict_json_loads(_pinned(_relative(parent, entry["cell_plan"]), pins["plan"]))
    metadata = strict_json_loads(sources["session_metadata.json"])
    photo = strict_json_loads(sources["photometric_lock.json"])
    if any(
        not isinstance(doc, dict) or doc.get("session_id") != session
        for doc in (plan, metadata, photo)
    ):
        raise ValueError("session identity differs across the worksheet, lock and plan")
    cells = plan.get("cells")
    if (
        plan.get("schema_id") != "kedalion.task1-cell-plan.v1"
        or not isinstance(cells, list)
        or len(cells) != planned
        or any(not isinstance(c, str) or not c.strip() or c.strip() == "TBD-measure" for c in cells)
        or len(set(cells)) != planned
    ):
        raise ValueError("invalid Task 1 cell plan")
    latest = latest_ledger_entries(sources["gate1_ledger.jsonl"])
    if not latest:
        raise ValueError("no saved episodes in the closed ledger")
    sheet = metadata.get("episode_cells")
    interpreted, _ = _cells(sheet, latest)
    if (
        interpreted["status"] != "RECORDED"
        or sheet.get("plan_sha256") != pins["plan"]
        or set(interpreted["per_cell"]) != set(cells)
    ):
        raise ValueError("a recorded worksheet bound to this cell plan is required")
    per_cell = {cell: {"saved_ids": [], "pass_ids": [], "shortfall": minimum} for cell in cells}
    for index, row in sorted(latest.items()):
        expected = row.get("sidecar_sha256")
        if (
            row.get("session_id") != session
            or not isinstance(expected, str)
            or not re.fullmatch("[0-9a-f]{64}", expected)
        ):
            raise ValueError(f"episode {index} lacks its session or original sidecar digest")
        with _open(folder / "sidecar" / f"episode_{index:06d}.jsonl") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"episode {index} sidecar differs from its latest ledger row")
        group = per_cell[sheet["episodes"][str(index)]]
        group["saved_ids"].append(index)
        if row["verdict"] == "PASS":
            group["pass_ids"].append(index)
            group["shortfall"] = max(0, minimum - len(group["pass_ids"]))
    return {
        "session_id": session,
        "sha256": pins,
        "saved": len(latest),
        "latest_pass": sum(len(c["pass_ids"]) for c in per_cell.values()),
        "placement_source": interpreted["source"],
        "per_cell": per_cell,
    }


def progress(inputs, sha256, root=Path(".")):
    inputs = Path(inputs)
    manifest = strict_json_loads(_pinned(inputs, sha256))
    if (
        not isinstance(manifest, dict)
        or manifest.get("schema_id") != "kedalion.session-cell-progress-inputs.v1"
    ):
        raise ValueError("unknown collection-progress manifest")
    entries = manifest.get("sessions")
    if (
        not isinstance(entries, list)
        or not entries
        or not all(isinstance(e, dict) for e in entries)
    ):
        raise ValueError("expected a nonempty list of closed session inputs")
    rules_raw = _read(root / "configs/data/task1_coverage.yaml")
    rules = yaml.safe_load(rules_raw)
    planned, minimum = rules["planned_cells"], rules["min_pass_per_cell"]
    if any(type(v) is not int or v < 1 for v in (planned, minimum)):
        raise ValueError("invalid Task 1 coverage settings")
    sessions = []
    seen = set()
    for entry in entries:
        if entry["session_id"] in seen:
            raise ValueError("duplicate input session ID")
        sessions.append(_session(inputs.parent, entry, planned, minimum))
        seen.add(entry["session_id"])
    return {
        "schema_id": "kedalion.session-cell-progress.v1",
        "scope": "CLOSED_SESSION_COLLECTION_PROGRESS",
        "inputs_sha256": sha256,
        "rules_sha256": sha256_hex(rules_raw),
        "planned_cells_per_session": planned,
        "min_pass_per_cell": minimum,
        "cross_session_cell_equivalence": "UNVERIFIED",
        "sessions": sessions,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--root", type=Path, default=Path("."))
    try:
        result = progress(**vars(parser.parse_args(argv)))
        print(canonical_json_line(result).decode().rstrip())
    except (ValueError, OSError, KeyError, TypeError, yaml.YAMLError) as exc:
        print(f"Collection progress refused: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
