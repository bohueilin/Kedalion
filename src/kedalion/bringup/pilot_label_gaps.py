"""Describe action-label disagreements in one archived reviewer-kept Task 7.39 pilot."""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

from kedalion.bringup import episode_labels
from kedalion.bringup.admission import latest_ledger_entries
from kedalion.bringup.collection_selection import _pilot, _raw_rows, _review_join
from kedalion.bringup.freeze import FreezeRefused
from kedalion.bringup.training_view import _path, _read
from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads


def _checked(path, digest):
    raw = _read(path)
    if sha256_hex(raw) != digest:
        raise ValueError(f"changed pinned source: {path.name}")
    return raw


def _pool(reports):
    ids = [r["episode_index"] for r in reports]
    frames = sum(r["frames"] for r in reports)
    motors = {}
    if frames:
        for name in episode_labels.MOTORS:
            rows = [r["magnitudes"]["by_joint"][name] for r in reports]
            motor = {"unit": rows[0]["unit"]}
            for key in ("proposed_minus_returned", "stored_minus_returned"):
                samples = [row[key] for row in rows]
                norm = math.hypot(
                    *(
                        s["rms"] * math.sqrt(r["frames"])
                        for r, s in zip(reports, samples, strict=True)
                    )
                )
                # Reports are in original episode order; ranges cannot overlap.
                best = max(range(len(samples)), key=lambda i: samples[i]["max_abs"])
                peak = samples[best]
                motor[key] = {
                    "rms": norm / math.sqrt(frames),
                    "nonzero_frames": sum(s["nonzero_frames"] for s in samples),
                    "peak": {
                        "max_abs": peak["max_abs"],
                        "episode_index": ids[best] if peak["max_abs"] else None,
                        "global_index": peak["first_peak_global_index"],
                    },
                }
            motors[name] = motor
    return {"episode_ids": ids, "frames": frames, "by_joint": motors}


def report(*, root, session_dir, dataset_dir, pilot_evidence, inputs, sha256):
    root, session_dir, dataset_dir, pilot_evidence, inputs = map(
        _path, (root, session_dir, dataset_dir, pilot_evidence, inputs)
    )
    spec = strict_json_loads(_checked(inputs, sha256))
    if not isinstance(spec, dict) or spec.get("schema_id") != "kedalion.pilot-label-gap-inputs.v1":
        raise ValueError("unknown pilot gap source index")
    session = spec["session_id"]
    if not isinstance(session, str) or not session.strip() or session.strip() == "TBD-measure":
        raise ValueError("expected the original session ID")
    ledger = _checked(session_dir / "gate1_ledger.jsonl", spec["ledger_sha256"])
    latest = latest_ledger_entries(ledger)
    ever_pass = set()
    for line in ledger.splitlines():
        row = strict_json_loads(line)
        if row.get("session_id", session) != session:
            raise ValueError("foreign session in pilot ledger")
        if row["verdict"] == "PASS":
            ever_pass.add(row["episode_index"])
    archive, labels, slot_timing = _pilot(root, pilot_evidence, latest)
    if archive.digest != spec["pilot_sha256sums"]:
        raise ValueError("Task 7.39 exit record differs from independent pilot pin")
    kept = sorted(i for i, label in labels.items() if label == "keep")
    pins = spec["episode_manifests"]
    if not kept or not isinstance(pins, dict) or set(pins) != {str(i) for i in kept}:
        raise ValueError("expected exactly one original manifest for every reviewer-kept episode")
    results = []
    lineage = []
    common = {}
    previous_stop = 0
    for i in sorted(labels):
        raw = _checked(
            session_dir / "sidecar" / f"episode_{i:06d}.jsonl", latest[i]["sidecar_sha256"]
        )
        joined = _review_join(
            archive,
            session_dir,
            session,
            i,
            _raw_rows(raw, i, reject_skips=slot_timing),
            slot_timing=slot_timing,
        )
        if labels[i] != "keep":
            continue
        pin = pins[str(i)]
        manifest = _path(inputs.parent / f"episode_{i:06d}.inputs.json")
        r = episode_labels.audit(dataset_dir, session_dir, manifest, pin, magnitudes=True)
        src = r["source_sha256"]
        if (
            r["episode_index"] != i
            or r["session_id"] != session
            or src["ledger"] != spec["ledger_sha256"]
            or src["sidecar"] != latest[i]["sidecar_sha256"]
            or r["gate1_verdict"] != latest[i]["verdict"]
        ):
            raise ValueError(f"episode {i} manifest differs from the original pilot or ledger")
        if r["dataset_from_index"] < previous_stop:
            raise ValueError("kept episode extents overlap or disagree with original order")
        previous_stop = r["dataset_to_index"]
        for name, value in (
            ("meta/info.json", src["info"]),
            ("meta/photometric_lock.json", src["photometric_lock"]),
            (r["data_shard"], src["data"]),
            (r["metadata_shard"], src["episode_metadata"]),
        ):
            if common.setdefault(name, value) != value:
                raise ValueError(f"conflicting dataset source bytes: {name}")
        results.append(r)
        lineage.append(
            {
                "episode_index": i,
                "manifest_sha256": pin,
                "frames": r["frames"],
                "gate1_verdict": r["gate1_verdict"],
                "raw_session_identity": r["raw_session_identity"],
                **joined,
            }
        )
    return {
        "schema_id": "kedalion.pilot-label-gaps.v1",
        "session_id": session,
        "inputs_sha256": sha256,
        "ledger_sha256": spec["ledger_sha256"],
        "pilot_sha256sums": archive.digest,
        "episodes": lineage,
        "review_kept": _pool(results),
        "kept_latest_pass": _pool([r for r in results if r["gate1_verdict"] == "PASS"]),
        "withdrawn_pass_ids": [
            i for i in kept if i in ever_pass and latest[i]["verdict"] != "PASS"
        ],
        "kept_without_recorded_pass_ids": [i for i in kept if i not in ever_pass],
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path("."))
    for name in ("session-dir", "dataset-dir", "pilot-evidence", "inputs"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--sha256", required=True)
    try:
        print(canonical_json_line(report(**vars(p.parse_args(argv)))).decode().rstrip())
    except (OSError, ValueError, TypeError, KeyError, FreezeRefused) as exc:
        print(f"Pilot action-label review refused: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
