"""Describe prospective multi-session episode identities from closed recording archives."""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

import yaml

from kedalion.bringup.session_cell_progress import _pinned, _relative, progress
from kedalion.evidence.canonical import canonical_json_line, strict_json_loads


def _ledger_history(data):
    """The caller verified this ledger via collection progress and reopened the same bytes."""
    latest = {}
    earlier_pass = set()
    for line in data.splitlines():
        row = strict_json_loads(line)
        index = row["episode_index"]
        previous = latest.get(index)
        if previous and previous["verdict"] == "PASS":
            earlier_pass.add((previous.get("session_id"), index, previous.get("sidecar_sha256")))
        latest[index] = row
    return latest, earlier_pass


def _session_rows(folder, session):
    sid, pins = session["session_id"], session["sha256"]
    meta = strict_json_loads(
        _pinned(folder / "session_metadata.json", pins["session_metadata.json"])
    )
    photo = strict_json_loads(
        _pinned(folder / "photometric_lock.json", pins["photometric_lock.json"])
    )
    latest, earlier_pass = _ledger_history(
        _pinned(folder / "gate1_ledger.jsonl", pins["gate1_ledger.jsonl"])
    )
    rows = []
    for index, row in latest.items():
        cell = {
            "session_id": sid,
            "plan_sha256": pins["plan"],
            "label": meta["episode_cells"]["episodes"][str(index)],
        }
        digest = row["sidecar_sha256"]
        rows.append(
            {
                "session_id": sid,
                "original_episode_index": index,
                "sidecar_sha256": digest,
                "latest_verdict": row["verdict"],
                "previously_passed": (sid, index, digest) in earlier_pass,
                "cell": cell,
                "review_index": None,
            }
        )
    for orphan in session["unledgered_finalized"]:
        rows.append(
            {
                "session_id": sid,
                "original_episode_index": orphan["episode_index"],
                "sidecar_sha256": orphan["sha256"],
                "latest_verdict": "UNKNOWN",
                "previously_passed": None,
                "cell": None,
                "review_index": None,
            }
        )
    facts = {
        "sha256": pins,
        "recorded_calibration_hash": meta.get("calibration_hash"),
        "recorded_camera_calibration_ids": meta.get("camera_calibration_ids"),
        "recorded_camera_locks": photo.get("locks"),
    }
    return facts, sorted(rows, key=lambda row: row["original_episode_index"])


def source_map(inputs: Path, sha256: str, root: Path = Path(".")) -> dict:
    """Index latest PASS source pairs for design review while preserving excluded originals."""
    inputs = Path(inputs)
    verified = progress(inputs, sha256, root)
    manifest = strict_json_loads(_pinned(inputs, sha256))
    folders = {
        entry["session_id"]: _relative(inputs.parent, entry["directory"])
        for entry in manifest["sessions"]
    }
    sessions = {}
    episodes = []
    for session in sorted(verified["sessions"], key=lambda source: source["session_id"]):
        sid = session["session_id"]
        sessions[sid], rows = _session_rows(folders[sid], session)
        episodes.extend(rows)
    for ordinal, row in enumerate(row for row in episodes if row["latest_verdict"] == "PASS"):
        row["review_index"] = ordinal
    return {
        "schema_id": "kedalion.cohort-source-map.v1",
        "scope": "COHORT_DESIGN_REVIEW_ONLY",
        "inputs_sha256": sha256,
        "coverage_rules_sha256": verified["rules_sha256"],
        "cross_session_cell_equivalence": verified["cross_session_cell_equivalence"],
        "normalization": "UNFITTED_NO_TRAINING_SPLIT",
        "sessions": sessions,
        "episodes": episodes,
        "by_latest_verdict": dict(Counter(row["latest_verdict"] for row in episodes)),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--root", type=Path, default=Path("."))
    try:
        result = source_map(**vars(parser.parse_args(argv)))
        print(canonical_json_line(result).decode().rstrip())
    except (ValueError, OSError, KeyError, TypeError, yaml.YAMLError) as exc:
        print(f"Cohort source map refused: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
