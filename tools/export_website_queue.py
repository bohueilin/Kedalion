"""Export a small, public comparison from the enrolled production-feed simulation archive."""

import argparse
import hashlib
import json
from pathlib import Path

from kedalion.sim.feed_fault_bench import verify_bench

REPORT_SHA = "0fb18bb2cfb4f834507afc076a7b7fbc2eb3cc0e86e74045db6e01e8ce4e5aed"
MANIFEST_SHA = "29da03e18c10af681782f39eca506ebdcab20788e23be353c4e070235415c0da"
BASELINE_SHA = "bff8659c3b70a2a0749839c00ccf74bc2f19a23de9600184aa71012ce02a67c5"
JOINT = "left_shoulder_pan.pos"


def read_pinned(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"source digest mismatch: {path.name}")
    return data


def trace_rows(trace, onset):
    """Earliest enrolled stopped-camera case, last pre-onset tick through the first stop."""
    hold = next(row["tick"] for row in trace[onset:] if row["supervisor_state"] == "HOLD")
    return [
        {
            "tick": row["tick"],
            "monitor_camera_age_s": row["monitor_camera_age_s"],
            "source_ancestry": row["source_ancestry"],
            "proposal_deg": row["proposal"][JOINT],
            "applied_deg": row["applied"][JOINT],
            "liveness_reaction": row["liveness_reaction"],
            "supervisor_state": row["supervisor_state"],
            "issue_outcome": row["issue_outcome"],
        }
        for row in trace[onset - 1 : hold + 1]
    ]


def build(archive, baseline_report):
    baseline = json.loads(read_pinned(baseline_report, BASELINE_SHA))
    checked = verify_bench(archive)
    if checked["manifest_sha256"] != MANIFEST_SHA:
        raise ValueError("unexpected source manifest digest")
    report = json.loads(read_pinned(archive / "report.json", REPORT_SHA))
    protocol = json.loads(read_pinned(archive / "protocol.json", report["protocol_sha256"]))
    onset = min(protocol["onset_ticks"])
    case = next(
        c
        for c in report["cases"]
        if c["condition"] == "camera_stopped" and c["onset_tick"] == onset
    )
    raw_trace = read_pinned(archive / case["trace_path"], case["trace_sha256"])
    fields = ("cases", "hold_cases", "ticks_to_hold", "changed_target_ticks_after_onset")
    return {
        "schema": 1,
        "study_id": report["study_id"],
        "scope": report["scope"],
        "manifest_sha256": MANIFEST_SHA,
        "report_sha256": REPORT_SHA,
        "protocol_sha256": report["protocol_sha256"],
        "case_count": checked["cases"],
        "tick_count": checked["ticks"],
        "baseline": {
            "report_sha256": BASELINE_SHA,
            "stopped_delay": baseline["conditions"]["camera_stopped"]["ticks_to_hold"],
        },
        "conditions": {
            name: {key: report["conditions"][name][key] for key in fields}
            for name in protocol["conditions"]
        },
        "selected": {
            "condition": case["condition"],
            "onset_tick": onset,
            "joint": JOINT,
            "trace_sha256": case["trace_sha256"],
            "rows": trace_rows([json.loads(line) for line in raw_trace.splitlines()], onset),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--baseline-report", required=True, type=Path)
    args = parser.parse_args()
    output = json.dumps(
        build(args.archive, args.baseline_report),
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(output + "\n")
