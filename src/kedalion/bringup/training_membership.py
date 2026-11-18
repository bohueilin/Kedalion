"""Compare a numeric checkpoint's declared episodes with one sealed collection session."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from kedalion.bringup.checkpoint_selection import audit
from kedalion.bringup.collection_selection import collection_report
from kedalion.bringup.freeze import FreezeRefused
from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex, strict_json_loads


def _compare(rows, selected, pilot):
    """Lists retain both denominators: saved session IDs and the checkpoint's declared IDs."""
    known = {e["episode_index"] for e in rows}
    included = [e for e in rows if e["episode_index"] in selected]
    omitted = [e for e in rows if e["episode_index"] not in selected]

    def ids(entries, field, value):
        return [e["episode_index"] for e in entries if e[field] == value]

    return {
        "declared_count": len(selected),
        "session_ledger_count": len(known),
        "declared_ids_absent_from_session_ledger": sorted(selected - known),
        "selected_gate1_pass": ids(included, "gate1_verdict", "PASS"),
        "selected_quarantined": {
            verdict: ids(included, "gate1_verdict", verdict)
            for verdict in ("HOLD", "INVALID_EVIDENCE")
        },
        "selected_conditional": ids(included, "gate1_verdict", "CONDITIONAL"),
        "excluded_gate1_pass": ids(omitted, "gate1_verdict", "PASS"),
        "pilot": {
            "selected_reviewer_rejects": ids(included, "review_label", "reject"),
            "omitted_reviewer_keeps": ids(omitted, "review_label", "keep"),
            "selected_without_review_label": ids(included, "review_label", None),
        }
        if pilot
        else None,
    }


def membership_report(
    root,
    session_dir,
    expected_session_id,
    card_evidence,
    rule,
    expected_rule_sha256,
    run_dir,
    spec,
    expected_spec_digest,
    *,
    pilot_evidence=None,
    original_session_indices=False,
):
    checkpoint = audit(rule, expected_rule_sha256, run_dir, spec, expected_spec_digest)
    source = collection_report(root, session_dir, card_evidence, pilot_evidence=pilot_evidence)
    if source["session_id"] != expected_session_id or expected_session_id == "TBD-measure":
        raise ValueError("recorded session_id must identify the expected session")
    # Reopen only the metadata whose exact bytes collection_report bound to the exit record.
    metadata_path = card_evidence / "session_metadata.json"
    if metadata_path.is_symlink() or not metadata_path.is_file():
        raise ValueError("missing or redirected sealed session metadata")
    raw = metadata_path.read_bytes()
    if sha256_hex(raw) != source["source_digests"]["session_metadata_sha256"]:
        raise ValueError("sealed session metadata changed during comparison")
    dataset = strict_json_loads(raw).get("dataset_repo_id")
    if dataset != checkpoint["rule"]["dataset_repo_id"] or dataset == "TBD-measure":
        raise ValueError("sealed session dataset_repo_id differs from checkpoint dataset")

    declared = checkpoint["training"]["declared_episode_selection"]
    selected = None
    if declared is None:
        status = "NO_EXPLICIT_EPISODE_LIST"
    elif not declared:
        status = "EMPTY_CONFIG_LIST"
    elif not original_session_indices:
        status = "INDEX_MAPPING_UNVERIFIED"
    else:
        status = "EXPLICIT_LIST_COMPARED"
        selected = set(declared)
    rows = [
        episode
        | {
            "declared_in_checkpoint": None
            if selected is None
            else episode["episode_index"] in selected
        }
        for episode in source["episodes"]
    ]
    return {
        "schema_id": "kedalion.training-membership.v1",
        "session_id": expected_session_id,
        "dataset_repo_id": dataset,
        "original_session_indices_declared": original_session_indices,
        "comparison_status": status,
        "declared_episode_selection": declared,
        "session_episodes": rows,
        "comparison": None
        if selected is None
        else _compare(rows, selected, pilot_evidence is not None),
        "unreconciled_session_files": source["unreconciled"],
        "session_source_digests": source["source_digests"],
        "checkpoint": checkpoint["checkpoint"],
        "selection_evidence": checkpoint["selection_evidence"],
        "rule_sha256": checkpoint["rule"]["sha256"],
        "spec_digest": checkpoint["spec"]["canonical_digest"],
        "resume_configured": checkpoint["training"]["resume_configured"],
        "parent_checkpoint_lineage": checkpoint["training"]["parent_checkpoint_lineage"],
        "original_dataset_bytes": "UNVERIFIED",
        "actual_training_consumption": "UNVERIFIED",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--session-dir", type=Path, required=True)
    parser.add_argument("--expected-session-id", required=True)
    parser.add_argument("--card-evidence", type=Path, required=True)
    parser.add_argument("--pilot-evidence", type=Path)
    parser.add_argument("--rule", type=Path, required=True)
    parser.add_argument("--expected-rule-sha256", required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--expected-spec-digest", required=True)
    parser.add_argument(
        "--original-session-indices",
        action="store_true",
        help="declare that this dataset retained the named session's original episode IDs",
    )
    args = parser.parse_args(argv)
    try:
        report = membership_report(**vars(args))
        print(canonical_json_bytes(report).decode())
    except (ValueError, KeyError, TypeError, OSError, FreezeRefused) as error:
        print(f"training membership refused: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
