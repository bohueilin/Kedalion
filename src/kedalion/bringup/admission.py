"""Gate 1 at record time: sidecar file lifecycle and the per-session admission ledger (design 3.6).

Rejected episodes are quarantined, not deleted: they stay in the LeRobot dataset and are left
out of training through the admitted-episode list (lerobot-train --dataset.episodes).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex, strict_json_loads
from kedalion.gates.episode_qa import EpisodeQAConfig
from kedalion.gates.verdicts import Gate1Verdict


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


@dataclass(frozen=True)
class Gate1ConfigSnapshot:
    """Immutable bytes used for both the session's thresholds and its ledger digests."""

    data: bytes

    def parse(self) -> EpisodeQAConfig:
        return EpisodeQAConfig.model_validate(yaml.safe_load(self.data))

    @classmethod
    def load(cls, path: Path) -> Gate1ConfigSnapshot:
        snapshot = cls(path.read_bytes())
        snapshot.parse()  # Retain the driver's startup validation before connecting.
        return snapshot


def _parse_ticks(raw: bytes) -> list[dict[str, Any]]:
    if not raw:
        raise ValueError("raw sidecar contains no rows")
    rows = []
    for number, line in enumerate(raw.splitlines(), start=1):
        try:
            row = strict_json_loads(line.decode("utf-8"))
        except (ValueError, RecursionError) as error:
            detail = str(error).encode("utf-8", errors="backslashreplace").decode("utf-8")
            raise ValueError(f"raw sidecar line {number}: {detail}"[:300]) from error
        if not isinstance(row, dict):
            raise ValueError(f"raw sidecar line {number} needs one JSON object")
        rows.append(row)
    return rows


def read_ticks(path: Path) -> list[dict[str, Any]]:
    return _parse_ticks(Path(path).read_bytes())


def admit_episode(
    sidecar: Path,
    episode_index: int,
    meta: Any,
    cfg: Any,
    qa_config_path: Path | Gate1ConfigSnapshot,
    ledger: Path,
    evaluate: Callable[[list, Any, Any], Any],
    make_tick: Callable[[dict], Any] = lambda raw: raw,
    *,
    session_id: str | None = None,
) -> str:
    """Bind the raw bytes evaluated and quarantine the entire attempt on a parse failure."""
    if type(episode_index) is not int or episode_index < 0:
        raise ValueError("episode index must be a nonnegative integer")
    if session_id is not None and (not isinstance(session_id, str) or not session_id.strip()):
        raise ValueError("expected a nonempty session_id")
    raw = Path(sidecar).read_bytes()
    if isinstance(qa_config_path, Gate1ConfigSnapshot):
        if cfg is not None:
            raise ValueError("a session config snapshot supplies its own parsed settings")
        config_bytes = qa_config_path.data
        cfg = qa_config_path.parse()
        binding = "PARSED_FROM_SESSION_SNAPSHOT"
    else:
        # Generic evaluator API: its caller may supply thresholds derived in memory.
        config_bytes = Path(qa_config_path).read_bytes()
        binding = "CALLER_SUPPLIED_CONFIG"
    try:
        rows = _parse_ticks(raw)
    except ValueError as error:
        verdict = "INVALID_EVIDENCE"
        findings = [{"id": "sidecar.parse", "severity": "CRITICAL", "message": str(error)}]
    else:
        result = evaluate([make_tick(row) for row in rows], meta, cfg)
        verdict = str(result.verdict)
        findings = [
            {"id": f.id, "severity": str(f.severity), "message": f.message} for f in result.findings
        ]
    entry = {
        "episode_index": episode_index,
        "verdict": Gate1Verdict(verdict).value,
        **({"session_id": session_id} if session_id is not None else {}),
        "findings": findings,
        "sidecar_sha256": sha256_hex(raw),
        "qa_config_sha256": sha256_hex(config_bytes),
        "qa_config_binding": binding,
    }
    with Path(ledger).open("ab") as handle:
        handle.write(canonical_json_bytes(entry) + b"\n")
    return verdict


def latest_ledger_entries(raw: bytes) -> dict[int, dict]:
    """Validate a single ledger byte snapshot before resolving its amendments."""
    latest = {}
    session = None
    for line_no, line in enumerate(raw.splitlines(), 1):
        try:
            row = strict_json_loads(line.decode("utf-8"))
            if not isinstance(row, dict):
                raise ValueError("expected an object")
            index = row.get("episode_index")
            if type(index) is not int or index < 0:
                raise ValueError("episode_index must be a nonnegative integer")
            if "session_id" in row:
                recorded = row["session_id"]
                if not isinstance(recorded, str) or not recorded.strip():
                    raise ValueError("expected a nonempty session_id")
                if session is not None and recorded != session:
                    raise ValueError("multiple recorded session identities")
                session = recorded
            Gate1Verdict(row.get("verdict"))
            latest[index] = row
        except (ValueError, RecursionError) as exc:
            raise ValueError(f"ledger line {line_no}: {exc}") from exc
    return latest


def admitted_episodes(ledger: Path, accept: Iterable[str] = ("PASS",)) -> list[int]:
    """Episode indices whose latest ledger verdict is in accept (default: PASS only)."""
    allowed = set(accept)
    latest = latest_ledger_entries(Path(ledger).read_bytes())
    return sorted(k for k, row in latest.items() if row["verdict"] in allowed)


def session_counts(ledger: Path) -> dict[str, int]:
    """Recorded-vs-kept counts per session (Table 6 gate governance)."""
    latest = latest_ledger_entries(Path(ledger).read_bytes())
    counts = {"recorded": len(latest)}
    for row in latest.values():
        verdict = row["verdict"]
        counts[verdict] = counts.get(verdict, 0) + 1
    return counts
