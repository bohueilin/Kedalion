"""Check Task 1 collection coverage for the original selected training view before Stage A."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

from kedalion.bringup.admission import latest_ledger_entries
from kedalion.bringup.data_card import card_report
from kedalion.bringup.training_view import verify_view
from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads


def _pin(path, expected):
    if path.is_symlink() or any(p.is_symlink() for p in path.parents):
        raise ValueError(f"linked input: {path.name}")
    raw = path.read_bytes()
    if sha256_hex(raw) != expected:
        raise ValueError(f"pinned digest mismatch: {path.name}")
    return strict_json_loads(raw)


def coverage_report(
    dataset_root: Path,
    session_dir: Path,
    receipt: Path,
    receipt_sha256: str,
    cell_plan: Path,
    cell_plan_sha256: str,
    metadata_sha256: str,
    root: Path = Path("."),
) -> dict:
    """Join the two owner pins and Task 7.52 source projection to the verified session and IDs."""
    ledger = session_dir / "gate1_ledger.jsonl"
    view = verify_view(dataset_root, ledger, receipt, receipt_sha256, require_dense=True)
    recorded = _pin(receipt, receipt_sha256)
    plan = _pin(cell_plan, cell_plan_sha256)
    metadata = _pin(session_dir / "session_metadata.json", metadata_sha256)
    rules_bytes = (root / "configs/data/task1_coverage.yaml").read_bytes()
    rules = yaml.safe_load(rules_bytes)
    planned, minimum = (rules[k] for k in ("planned_cells", "min_pass_per_cell"))
    if any(type(n) is not int or n < 1 for n in (planned, minimum)):
        raise ValueError("invalid Task 1 coverage settings")
    cells = plan.get("cells") if isinstance(plan, dict) else None
    if (
        not isinstance(cells, list)
        or plan.get("schema_id") != "kedalion.task1-cell-plan.v1"
        or plan.get("session_id") != recorded["session_id"]
        or len(cells) != planned
        or any(not isinstance(c, str) or not c.strip() or c.strip() == "TBD-measure" for c in cells)
        or len(set(cells)) != planned
    ):
        raise ValueError(f"need the pinned plan with {planned} distinct cells for this session")
    data = ledger.read_bytes()
    latest = latest_ledger_entries(data)
    if sha256_hex(data) != recorded["ledger_sha256"] or any(
        not isinstance(row.get("sidecar_sha256"), str)
        or not re.fullmatch(r"[0-9a-f]{64}", row["sidecar_sha256"])
        for row in latest.values()
    ):
        raise ValueError("need the view's exact ledger and each original saved sidecar digest")
    sidecars = session_dir / "sidecar"
    if sidecars.is_symlink() or any(
        (sidecars / f"episode_{i:06d}.jsonl").is_symlink() for i in latest
    ):
        raise ValueError("linked saved sidecar")
    # Use the same producer as Task 7.52. Its read-only projection rechecks sidecars, prints
    # nothing and writes no exit record. Unrelated data-card fields may still be incomplete.
    card = card_report(session_dir)
    selected = view["selected_episode_ids"]
    if (
        card["sources"]
        != {
            "session_metadata.json": metadata_sha256,
            "gate1_ledger.jsonl": recorded["ledger_sha256"],
            "photometric_lock.json": recorded["photometric_lock_sha256"],
        }
        or card["metadata"] != metadata
        or metadata.get("session_id") != recorded["session_id"]
        or card["admitted_episodes"] != selected
    ):
        raise ValueError("cell sources, selected IDs or session differ from pinned inputs")
    obs = metadata.get("episode_cells") or {}
    if (
        card["cells"]["status"] != "RECORDED"
        or obs.get("plan_sha256") != cell_plan_sha256
        or set(obs["cells"]) != set(cells)
    ):
        raise ValueError("need a complete owner-recorded assignment to this prospective cell plan")
    memberships = {cell: [] for cell in cells}
    for i in selected:
        memberships[obs["episodes"][str(i)]].append(i)
    per_cell = {
        cell: {"selected_episode_ids": ids, "shortfall": max(0, minimum - len(ids))}
        for cell, ids in memberships.items()
    }
    return {
        "schema_id": "kedalion.stage-a-cell-coverage.v1",
        "session_id": recorded["session_id"],
        "cell_plan_sha256": cell_plan_sha256,
        "session_metadata_sha256": metadata_sha256,
        "ledger_sha256": recorded["ledger_sha256"],
        "photometric_lock_sha256": recorded["photometric_lock_sha256"],
        "rules_sha256": sha256_hex(rules_bytes),
        "planned_cells": planned,
        "min_pass_per_cell": minimum,
        "assignment_source": obs["source"],
        "assignment_basis": "Placements and before-collection pin custody are owner attestations.",
        "saved_episodes": card["counts"]["saved"],
        "training_view": view,
        "selected_episode_ids": selected,
        "per_cell": per_cell,
        "meets_coverage": all(not value["shortfall"] for value in per_cell.values()),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dataset-root", "session-dir", "receipt", "cell-plan"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    for name in ("receipt-sha256", "cell-plan-sha256", "metadata-sha256"):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--print-episodes", action="store_true")
    args = vars(parser.parse_args(argv))
    only_ids = args.pop("print_episodes")
    try:
        result = coverage_report(**args)
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
        print(f"Coverage check refused: {exc}", file=sys.stderr)
        return 2
    if not only_ids:
        print(canonical_json_line(result).decode().rstrip())
    if not result["meets_coverage"]:
        deficits = [
            f"{cell} short {v['shortfall']}"
            for cell, v in result["per_cell"].items()
            if v["shortfall"]
        ]
        print("Insufficient Stage A cell coverage: " + ", ".join(deficits), file=sys.stderr)
        return 1
    if only_ids:
        print(",".join(map(str, result["selected_episode_ids"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
