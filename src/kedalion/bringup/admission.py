"""Gate 1 at record time: sidecar file lifecycle and the per-session admission ledger (design 3.6).

Rejected episodes are quarantined, not deleted: they stay in the LeRobot dataset and are left
out of training through the admitted-episode list (lerobot-train --dataset.episodes).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex


def attempt_path(session_dir: Path, phase: str, episode_index: int, attempt: int) -> Path:
    return Path(session_dir) / "sidecar" / f"{phase}_{episode_index:06d}.attempt{attempt}.jsonl"


def finalize_attempt(path: Path, saved: bool) -> Path:
    """Saved episode -> sidecar/episode_<k>.jsonl; re-recorded -> sidecar/discarded/<name>."""
    path = Path(path)
    if saved:
        target = path.parent / (path.name.split(".attempt")[0] + ".jsonl")
    else:
        target = path.parent / "discarded" / path.name
        target.parent.mkdir(exist_ok=True)
    if target.exists():
        raise FileExistsError(target)
    return path.rename(target)


def read_ticks(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()]


def admit_episode(
    sidecar: Path,
    episode_index: int,
    meta: Any,
    cfg: Any,
    qa_config_path: Path,
    ledger: Path,
    evaluate: Callable[[list, Any, Any], Any],
    make_tick: Callable[[dict], Any] = lambda raw: raw,
) -> str:
    """Run Gate 1 on one saved episode and append its verdict to the session ledger."""
    ticks = [make_tick(raw) for raw in read_ticks(sidecar)]
    result = evaluate(ticks, meta, cfg)
    entry = {
        "episode_index": episode_index,
        "verdict": str(result.verdict),
        "findings": [
            {"id": f.id, "severity": str(f.severity), "message": f.message} for f in result.findings
        ],
        "sidecar_sha256": sha256_hex(Path(sidecar).read_bytes()),
        "qa_config_sha256": sha256_hex(Path(qa_config_path).read_bytes()),
    }
    with Path(ledger).open("ab") as handle:
        handle.write(canonical_json_bytes(entry) + b"\n")
    return entry["verdict"]


def admitted_episodes(ledger: Path, accept: Iterable[str] = ("PASS",)) -> list[int]:
    """Episode indices whose latest ledger verdict is in accept (default: PASS only)."""
    latest: dict[int, str] = {}
    for line in Path(ledger).read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        latest[entry["episode_index"]] = entry["verdict"]
    allowed = set(accept)
    return sorted(k for k, verdict in latest.items() if verdict in allowed)


def session_counts(ledger: Path) -> dict[str, int]:
    """Recorded-vs-kept counts per session (Table 6 gate governance)."""
    latest: dict[int, str] = {}
    for line in Path(ledger).read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        latest[entry["episode_index"]] = entry["verdict"]
    counts = {"recorded": len(latest)}
    for verdict in latest.values():
        counts[verdict] = counts.get(verdict, 0) + 1
    return counts
