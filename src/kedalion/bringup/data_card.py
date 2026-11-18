"""Task 7.52: design 3.7 data card from recorded session facts, with source digests."""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.evidence.canonical import sha256_hex
from kedalion.gates.verdicts import Gate1Verdict

FILES = ("session_metadata.json", "gate1_ledger.jsonl", "photometric_lock.json")
FIELDS = (
    "session_id",
    "dataset_repo_id",
    "placement_box",
    "yaw_range_deg",
    "lighting",
    "distractors",
    "operator",
    "calibration_hash",
    "camera_calibration_ids",
)
CRITERION = "block1-21-data-card"
# F-08 data card: re-recorded attempts are discarded sidecars with no cell, and no reviewer
# selection record is a card source (Gate 1's latest PASS alone admits), so neither is counted.
ATTEMPTS = "UNAVAILABLE: re-recorded attempts carry no cell in any card source"
REVIEWER = "UNAVAILABLE: no reviewer-selection record is a card source"


def _unique_object(pairs):
    keys = [key for key, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError(f"JSON source has duplicate keys: {sorted(keys)}")
    return dict(pairs)


def _cells(record, latest: dict) -> tuple[dict, bool]:
    """Per-cell saved/kept/excluded from owner-recorded episode_cells; (report, unverified)."""
    labels = dict(attempts=ATTEMPTS, reviewer_exclusions=REVIEWER)
    if record is None:
        reason = "session_metadata.json has no episode_cells record"
        return dict(status="UNAVAILABLE", reason=reason, **labels), False
    cells = record.get("cells") if isinstance(record, dict) else None
    episodes = record.get("episodes") if isinstance(record, dict) else None
    source = record.get("source") if isinstance(record, dict) else None
    if not _text(source) or source.strip().partition(":")[0].upper() == "UNAVAILABLE":
        reason = "episode_cells has no source (provenance)"
    elif (
        not isinstance(cells, list)
        or not cells
        or not all(_text(cell) for cell in cells)
        or len(set(cells)) != len(cells)
    ):
        reason = "episode_cells.cells must list unique cell ids"
    elif (
        not isinstance(episodes, dict)
        or any(not re.fullmatch("0|[1-9][0-9]*", key) for key in episodes)
        or any(cell not in cells for cell in episodes.values())
    ):
        reason = "episode_cells.episodes must map episode indices to listed cells"
    elif {int(key) for key in episodes} != set(latest):
        reason = "episode_cells.episodes must assign exactly the ledger's saved episodes"
    else:
        reason = None
    if reason:
        return dict(status="UNAVAILABLE", reason=reason, **labels), True
    per_cell = {
        cell: dict(saved=0, kept=0, excluded=0, exclusion_reasons={}, findings={}) for cell in cells
    }
    for index, row in sorted(latest.items()):
        counts = per_cell[episodes[str(index)]]
        counts["saved"] += 1
        if row["verdict"] == "PASS":
            counts["kept"] += 1
            continue
        counts["excluded"] += 1
        reasons = counts["exclusion_reasons"]
        reasons[row["verdict"]] = reasons.get(row["verdict"], 0) + 1
        for finding in [f["id"] for f in row.get("findings", [])] or ["UNAVAILABLE"]:
            counts["findings"][finding] = counts["findings"].get(finding, 0) + 1
    report = dict(status="RECORDED", source=record["source"], per_cell=per_cell)
    return report | labels, False


def _text(value):
    return isinstance(value, str) and bool(value.strip()) and value != "TBD-measure"


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _range(value):
    return (
        isinstance(value, list)
        and len(value) == 2
        and all(_number(v) for v in value)
        and value[0] <= value[1]
    )


def _source_bytes(session: Path) -> dict[str, bytes]:
    return {name: (session / name).read_bytes() for name in FILES}


def card_report(session: Path) -> dict:
    session = Path(session)
    return _project(session, _source_bytes(session))


def _project(session, raw) -> dict:
    metadata = json.loads(raw[FILES[0]], object_pairs_hook=_unique_object)
    photometric = json.loads(raw[FILES[2]])
    if not isinstance(metadata, dict) or not isinstance(photometric, dict):
        raise ValueError("metadata and photometric sources must be objects")
    rows = {}
    session_id = photometric.get("session_id")
    for line in raw[FILES[1]].splitlines():
        row = json.loads(line, object_pairs_hook=_unique_object)
        if not isinstance(row, dict):
            raise ValueError("ledger row must be an object")
        index, verdict = row.get("episode_index"), row.get("verdict")
        if type(index) is not int or index < 0 or verdict not in tuple(Gate1Verdict):
            raise ValueError("ledger has an invalid episode/verdict")
        if "session_id" in row and row["session_id"] != session_id:
            raise ValueError("ledger and photometric session identities differ")
        rows[index] = row
    if not rows:
        raise ValueError("ledger has no saved episodes")
    for index, row in rows.items():
        findings = row.get("findings", [])
        if not isinstance(findings, list) or not all(
            isinstance(finding, dict) and _text(finding.get("id")) for finding in findings
        ):
            raise ValueError(f"ledger episode {index}: malformed findings")
        if "sidecar_sha256" in row:
            sidecar = session / "sidecar" / f"episode_{index:06d}.jsonl"
            if not sidecar.is_file() or sha256_hex(sidecar.read_bytes()) != row["sidecar_sha256"]:
                raise ValueError(f"ledger episode {index}: sidecar missing or digest differs")
    missing = [
        f"metadata.{name}"
        for name in FIELDS
        if name not in metadata or metadata[name] is None or metadata[name] == "TBD-measure"
    ]
    if _text(metadata.get("session_id")) and metadata.get("session_id") != photometric.get(
        "session_id"
    ):
        raise ValueError("metadata and photometric session identities differ")
    for name in ("session_id", "dataset_repo_id", "operator"):
        if name in metadata and (not isinstance(metadata[name], str) or not metadata[name].strip()):
            missing.append(f"metadata.{name}")
    if "calibration_hash" in metadata and not re.fullmatch(
        "[0-9a-f]{64}", str(metadata["calibration_hash"])
    ):
        missing.append("metadata.calibration_hash")
    box = metadata.get("placement_box")
    if box is not None and not (
        isinstance(box, dict)
        and _text(box.get("frame"))
        and _text(box.get("source"))
        and _range(box.get("x_m"))
        and _range(box.get("y_m"))
    ):
        missing.append("metadata.placement_box")
    if "yaw_range_deg" in metadata and not _range(metadata["yaw_range_deg"]):
        missing.append("metadata.yaw_range_deg")
    lighting = metadata.get("lighting")
    if lighting is not None and (
        not isinstance(lighting, list)
        or not lighting
        or any(
            not isinstance(light, dict)
            or not _text(light.get("id"))
            or not _text(light.get("instrument"))
            or not _number(light.get("lux"))
            or light["lux"] < 0
            for light in lighting
        )
    ):
        missing.append("metadata.lighting")
    if "distractors" in metadata and not isinstance(metadata["distractors"], list):
        missing.append("metadata.distractors")
    locks = photometric.get("locks", {})
    if not locks:
        missing.append("photometric.locks")
    for camera, lock in locks.items():
        written, readback = lock.get("written", {}), lock.get("readback", {})
        names = [name.lower().replace("_", " ") for name in written]
        if (
            not written
            or written != readback
            or not any("exposure" in n and "auto" not in n and "mode" not in n for n in names)
            or not any("white balance" in n and "auto" not in n for n in names)
        ):
            missing.append(f"photometric.locks.{camera}")
    if "camera_calibration_ids" in metadata and (
        not isinstance(metadata["camera_calibration_ids"], dict)
        or set(metadata["camera_calibration_ids"]) != set(locks)
        or not all(_text(v) for v in metadata["camera_calibration_ids"].values())
    ):
        missing.append("metadata.camera_calibration_ids")
    admitted = sorted(index for index, row in rows.items() if row["verdict"] == "PASS")
    cells, cells_unverified = _cells(metadata.get("episode_cells"), rows)
    if cells_unverified:
        missing.append("metadata.episode_cells")
    return dict(
        schema_version=1,
        metadata=metadata,
        photometric=photometric,
        counts=dict(saved=len(rows), admitted=len(admitted), quarantined=len(rows) - len(admitted)),
        admitted_episodes=admitted,
        cells=cells,
        unverified=sorted(set(missing)),
        completeness="INCOMPLETE" if missing else "COMPLETE",
        sources={name: sha256_hex(data) for name, data in raw.items()},
    )


def build(root: Path, session: Path, evidence: Path, run_id: str):
    root, session, evidence = Path(root), Path(session), Path(evidence)
    original = _source_bytes(session)
    report = _project(session, original)
    # JSON is the full card; this Markdown is a compact reader index to the sealed sources.
    prose = "# Dataset data card\n\n"
    prose += f"Completeness: {report['completeness']}\n\n"
    prose += f"Unverified fields: {report['unverified']}\n\n"
    prose += "\n".join(f"- {k}: {v}" for k, v in report["counts"].items())
    cells = report["cells"]
    prose += f"\n\nPer-cell counts: {cells['status']}"
    prose += f" ({cells.get('reason') or cells['source']})\n\n"
    prose += "\n".join(f"- {cell}: {v}" for cell, v in cells.get("per_cell", {}).items())
    prose += f"\n- attempts: {cells['attempts']}\n- reviewer exclusions: "
    prose += f"{cells['reviewer_exclusions']}\n"
    prose += "\n\nRecorded metadata and photometric read-back:\n\n```json\n"
    prose += json.dumps(
        {k: report[k] for k in ("metadata", "photometric")}, ensure_ascii=False, indent=2
    )
    prose += "\n```\n\nSource digests are in data_card.json. Missing facts are never inferred.\n"
    seal_measurement(evidence, {"data_card.json": report}, original)
    # Add the human-readable projection before the final seal, without changing source bytes.
    from kedalion.evidence.bundle import write_manifest, write_sha256sums

    (evidence / "data_card.md").write_text(prose, encoding="utf-8")
    write_manifest(evidence)
    write_sha256sums(evidence)
    record, path = record_measurement(
        root,
        evidence,
        criterion=CRITERION,
        threshold="TBD-measure",
        comparator="record",
        unit="saved episodes",
        label="TBD-measure design 3.7 dataset data card",
        measured_value=float(report["counts"]["saved"]),
        run_id=run_id,
    )
    return record, path, report


def main(argv=None):
    parser = argparse.ArgumentParser(prog="data_card")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--session-dir", type=Path, required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args(argv)
    try:
        record, path, report = build(args.root, args.session_dir, args.evidence_dir, args.run_id)
    except (ValueError, OSError, KeyError) as error:
        print(f"data_card: {error}")
        return 2
    print(json.dumps({key: report[key] for key in ("counts", "completeness", "unverified")}))
    print(f"{record.outcome} {path.as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
