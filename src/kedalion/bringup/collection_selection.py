"""F-08 collection selection by cell from the sealed data card and optional Task 7.39 pilot."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from kedalion.bringup import data_card, pilot_freeze
from kedalion.bringup.freeze import FreezeRefused, bound_record
from kedalion.bringup.gate1_sidecar import NS_PER_S, captured_rows, gate1_ticks
from kedalion.evidence.canonical import (
    canonical_json_bytes,
    canonical_json_line,
    sha256_hex,
    strict_json_loads,
)
from kedalion.gates.episode_qa import EpisodeMeta, sidecar_line
from kedalion.gates.verdicts import Gate1Verdict


def _read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"missing or linked archive file {path.name}")
    return path.read_bytes()


class _Sealed:
    def __init__(self, root, directory, criterion):
        self.directory = Path(directory)
        record = bound_record(root, criterion, directory, accept=("RECORDED",))
        self.digest = record.sha256sums_digest
        sums = _read(directory / "SHA256SUMS")
        if record.criterion != criterion or sha256_hex(sums) != self.digest:
            raise ValueError(f"{criterion}: incorrect exit record or changed evidence")
        self.files = {
            name: digest
            for digest, name in (line.split("  ", 1) for line in sums.decode().splitlines())
        }

    def read(self, name):
        data = _read(self.directory / name)
        if sha256_hex(data) != self.files.get(name):
            raise ValueError(f"unbound sealed source {name}")
        return data


def _card(root, session, card_dir):
    archive = _Sealed(root, card_dir, data_card.CRITERION)
    card = strict_json_loads(archive.read("data_card.json"))
    sources = {}
    for name in data_card.FILES:
        data = archive.read(name)
        if sha256_hex(data) != card["sources"].get(name) or data != _read(session / name):
            raise ValueError(f"session source differs from data card: {name}")
        sources[name] = data
    meta = strict_json_loads(sources["session_metadata.json"])
    session_id = meta.get("session_id")
    locks = strict_json_loads(sources["photometric_lock.json"])
    if (
        not isinstance(session_id, str)
        or not session_id.strip()
        or locks.get("session_id") != session_id
    ):
        raise ValueError("data card session identity missing or disagrees with photometric locks")
    latest = {}
    for line in sources["gate1_ledger.jsonl"].splitlines():
        row = strict_json_loads(line)
        index = row["episode_index"]
        if (
            type(index) is not int
            or index < 0
            or row["verdict"] not in tuple(Gate1Verdict)
            or row.get("session_id", session_id) != session_id
        ):
            raise ValueError("invalid Gate 1 ledger episode, session or verdict")
        latest[index] = row
    if not latest:
        raise ValueError("empty Gate 1 ledger")
    cells, _ = data_card._cells(meta.get("episode_cells"), latest)
    if cells != card["cells"]:
        raise ValueError("recorded per-cell projection differs from the data card sources")
    return archive, session_id, latest, cells, meta.get("episode_cells")


def _raw_rows(data, index, *, reject_skips=False):
    rows = captured_rows(
        [strict_json_loads(line) for line in data.splitlines()], index, reject_skips=reject_skips
    )
    if not rows or any(
        not isinstance(row, dict)
        or row.get("phase") != "record"
        or type(row.get("episode_index")) is not int
        or row["episode_index"] != index
        or type(row.get("tick")) is not int
        or row["tick"] != tick
        for tick, row in enumerate(rows)
    ):
        raise ValueError(
            f"record sidecar has no ticks or wrong episode, phase or tick sequence: {index}"
        )
    return rows


def _pilot(root, directory, saved):
    if directory is None:
        return None, {}, False
    archive = _Sealed(root, directory, pilot_freeze.CRITERION)
    labels = strict_json_loads(archive.read("review.json"))
    report = strict_json_loads(archive.read("pilot.json"))
    if (
        not isinstance(labels, dict)
        or not labels
        or any(
            re.fullmatch(r"0|[1-9][0-9]*", key) is None or value not in pilot_freeze.LABELS
            for key, value in labels.items()
        )
    ):
        raise ValueError("invalid Task 7.39 review labels")
    indexed = {int(key): value for key, value in labels.items()}
    for suffix in ("meta.json", "ticks.jsonl"):
        expected = {f"episode_{i:06d}.{suffix}" for i in indexed}
        actual = {
            key
            for key in archive.files
            if key.startswith("episode_") and key.endswith("." + suffix)
        }
        if expected != actual:
            raise ValueError("Task 7.39 review and sealed pilot episode files differ")
    if (
        not indexed.keys() <= saved.keys()
        or set(report["verdicts"]) != set(labels)
        or report["kept"] != sorted(i for i, label in indexed.items() if label == "keep")
    ):
        raise ValueError("pilot review, sealed report and saved episode identities disagree")
    return archive, indexed, report["qa_gate_version"].startswith("gate1-v2.")


def _review_join(pilot, session, session_id, index, raw, *, slot_timing):
    stem = f"episode_{index:06d}"
    meta_bytes = pilot.read(f"{stem}.meta.json")
    ticks_bytes = pilot.read(f"{stem}.ticks.jsonl")
    meta = EpisodeMeta.model_validate(strict_json_loads(meta_bytes))
    if meta.session_id != session_id or meta.episode_index != index:
        raise ValueError(f"pilot episode {index} belongs to another session or episode")
    if meta.t_start_s != raw[0]["t_loop_start"] / NS_PER_S or (
        meta.t_end_s != raw[-1]["t_send_end"] / NS_PER_S
    ):
        raise ValueError(f"pilot episode {index} interval differs from the raw sidecar")
    local = session / "gate1" / stem
    converted = gate1_ticks(raw, meta.fps, sorted(meta.cameras), slot_timing=slot_timing)
    current = b"".join(sidecar_line(tick) for tick in converted)
    matches = current == ticks_bytes
    identity_recorded = matches and any(
        cam.returned_frame is not None for tick in converted for cam in tick.cameras.values()
    )
    if not matches and not slot_timing:
        # The earlier converter ignored every camera identity flag. Only this one
        # whole-episode projection is a historical format; never erase a selective subset.
        previous = b"".join(
            canonical_json_line(
                tick.model_dump(mode="json", exclude={"cameras": {"__all__": {"returned_frame"}}})
            )
            for tick in converted
        )
        matches = previous == ticks_bytes
    if (
        _read(local / "meta.json") != meta_bytes
        or _read(local / "ticks.jsonl") != ticks_bytes
        or not matches
    ):
        raise ValueError(f"pilot episode {index}: Gate 1 conversion differs from saved raw sidecar")
    return {
        "pilot_returned_frame_evidence": (
            "recorded_in_projection" if identity_recorded else "unavailable_in_archived_projection"
        ),
        "pilot_meta_sha256": sha256_hex(meta_bytes),
        "pilot_ticks_sha256": sha256_hex(ticks_bytes),
    }


def _discarded(folder):
    found = {}
    if folder.is_symlink() or folder.exists() and not folder.is_dir():
        raise ValueError("invalid discarded attempt directory")
    seen = set()
    for file in sorted(folder.iterdir()) if folder.exists() else ():
        match = re.fullmatch(r"episode_([0-9]{6,})\.attempt([1-9][0-9]*)\.jsonl", file.name)
        if match is None or f"{int(match[1]):06d}" != match[1]:
            raise ValueError(f"unexpected discarded attempt filename {file.name}")
        index = int(match[1])
        data = _read(file)
        digest = sha256_hex(data)
        _raw_rows(data, index)
        if digest in seen:
            raise ValueError("duplicate discarded sidecar bytes")
        seen.add(digest)
        found[file.name] = {
            "file": file.name,
            "episode_index": index,
            "attempt": int(match[2]),
            "sha256": digest,
            "cell": None,
        }
    return found


def _unreconciled(directory, latest):
    saved_names = {f"episode_{k:06d}.jsonl" for k in latest}
    result = []
    for file in sorted(directory.glob("episode_*.jsonl")):
        if file.name in saved_names:
            continue
        pattern = re.fullmatch(r"episode_([0-9]{6,})(?:\.attempt([1-9][0-9]*))?\.jsonl", file.name)
        if pattern is None or f"{int(pattern[1]):06d}" != pattern[1]:
            raise ValueError(f"unrecognized episode sidecar filename: {file.name}")
        result.append(
            {
                "file": file.name,
                "kind": "unfinished" if pattern[2] else "outside_ledger",
                "sha256": sha256_hex(_read(file)),
            }
        )
    return result


def _assign(path, session_id, metadata_digest, cells, discarded):
    if path is None:
        return None
    raw = _read(path)
    log = strict_json_loads(raw)
    if (
        cells is None
        or not isinstance(log, dict)
        or type(log.get("schema_version")) is not int
        or log["schema_version"] != 1
        or log.get("session_id") != session_id
        or log.get("session_metadata_sha256") != metadata_digest
        or not isinstance(log.get("source"), str)
        or not log["source"].strip()
        or not isinstance(log.get("assignments"), list)
    ):
        raise ValueError(
            "discard cell log needs recorded planned cells, session, metadata digest and source"
        )
    for assignment in log["assignments"]:
        if not isinstance(assignment, dict):
            raise ValueError("discard cell assignment must be an object")
        file, cell = assignment.get("file"), assignment.get("cell")
        if (
            not isinstance(file, str)
            or file not in discarded
            or not isinstance(cell, str)
            or cell not in cells
        ):
            raise ValueError("discard assignment names an unknown file or cell")
        if assignment.get("sha256") != discarded[file]["sha256"]:
            raise ValueError(f"discard assignment digest differs: {file}")
        if discarded[file]["cell"] is not None:
            raise ValueError(f"duplicate discard cell assignment: {file}")
        discarded[file]["cell"] = cell
    return sha256_hex(raw)


def collection_report(root, session, card_evidence, *, pilot_evidence=None, discard_cells=None):
    card, session_id, latest, known_cells, definition = _card(root, session, card_evidence)
    pilot, labels, slot_timing = _pilot(root, pilot_evidence, latest)
    metadata_digest = card.files["session_metadata.json"]
    recorded_cells = known_cells.get("per_cell")
    episodes = []
    for index, row in sorted(latest.items()):
        data = _read(session / "sidecar" / f"episode_{index:06d}.jsonl")
        digest = sha256_hex(data)
        if row.get("sidecar_sha256") != digest:
            raise ValueError(
                f"episode {index}: sidecar digest missing or differs from latest ledger row"
            )
        raw = _raw_rows(data, index, reject_skips=slot_timing and index in labels)
        entry = {
            "episode_index": index,
            "sidecar_sha256": digest,
            "gate1_verdict": row["verdict"],
            "cell": definition["episodes"][str(index)] if recorded_cells is not None else None,
            "review_label": labels.get(index),
        }
        if index in labels:
            entry.update(
                _review_join(pilot, session, session_id, index, raw, slot_timing=slot_timing)
            )
        episodes.append(entry)
    discarded = _discarded(session / "sidecar/discarded")
    saved_digests = {row["sidecar_sha256"] for row in episodes}
    if any(row["sha256"] in saved_digests for row in discarded.values()):
        raise ValueError("same sidecar bytes counted both saved and discarded")
    unreconciled = _unreconciled(session / "sidecar", latest)
    worksheet = _assign(discard_cells, session_id, metadata_digest, recorded_cells, discarded)
    unassigned = sum(row["cell"] is None for row in discarded.values())
    per_cell = None
    if recorded_cells is not None:
        per_cell = {}
        for cell, gate_counts in recorded_cells.items():
            saved = [row for row in episodes if row["cell"] == cell]
            reviews = (
                {
                    "keep": sum(e["review_label"] == "keep" for e in saved),
                    "reject": sum(e["review_label"] == "reject" for e in saved),
                    "unreviewed_saved": sum(e["review_label"] is None for e in saved),
                    "review_keep_and_gate1_pass": sum(
                        e["review_label"] == "keep" and e["gate1_verdict"] == "PASS" for e in saved
                    ),
                }
                if pilot is not None
                else None
            )
            count = sum(row["cell"] == cell for row in discarded.values())
            per_cell[cell] = {
                "gate1": gate_counts,
                "review": reviews,
                "assigned_recorded_discards": count,
                "retained_attempts_in_cell": None
                if unassigned or unreconciled
                else len(saved) + count,
            }
    return {
        "schema_id": "kedalion.collection-selection.v1",
        "session_id": session_id,
        "scope": "saved ledger episodes and retained discarded record sidecars",
        "cell_source": known_cells.get("source"),
        "unavailable_cells_reason": known_cells.get("reason"),
        "source_digests": {
            "card_sha256sums": card.digest,
            "session_metadata_sha256": metadata_digest,
            "ledger_sha256": card.files["gate1_ledger.jsonl"],
            "pilot_sha256sums": pilot.digest if pilot else None,
            "pilot_review_sha256": pilot.files["review.json"] if pilot else None,
            "discard_cell_log_sha256": worksheet,
        },
        "retained_attempts": {
            "saved": len(episodes),
            "discarded": len(discarded),
            "unassigned_discards": unassigned,
        },
        "pre_record_refusals": None,
        "reviewer_rejection_reasons": None,
        "per_cell": per_cell,
        "episodes": episodes,
        "discarded": list(discarded.values()),
        "unreconciled": unreconciled,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--session-dir", type=Path, required=True)
    parser.add_argument("--card-evidence", type=Path, required=True)
    parser.add_argument("--pilot-evidence", type=Path)
    parser.add_argument("--discard-cells", type=Path)
    args = parser.parse_args(argv)
    try:
        report = collection_report(
            args.root,
            args.session_dir,
            args.card_evidence,
            pilot_evidence=args.pilot_evidence,
            discard_cells=args.discard_cells,
        )
        print(canonical_json_bytes(report).decode("utf-8"))
    except (ValueError, KeyError, TypeError, OSError, FreezeRefused) as error:
        print(f"collection selection refused: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
