"""Week-0 gate status and the energize precondition (plan rule 4)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from kedalion.exit_criteria import exit_record_path, load_exit_record

WEEK0_CONFIG = Path("configs/gates/week0.yaml")


class EnergizeRefused(RuntimeError):
    """Raised before any step that would enable servo torque without its preconditions."""


@dataclass(frozen=True)
class GateRow:
    criterion: str
    status: str  # an outcome, "MISSING", or "UNREADABLE: <reason>"
    closed: bool


def _load(config_path: Path) -> dict:
    data = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    if data.get("schema_version") != 1:
        raise ValueError(f"{config_path}: unsupported schema_version")
    return data


def _row(root: Path, criterion: str, accept: list[str]) -> GateRow:
    path = exit_record_path(root, criterion)
    if not path.is_file():
        return GateRow(criterion, "MISSING", False)
    try:
        outcome = load_exit_record(path).outcome
    except (ValueError, OSError) as error:
        return GateRow(criterion, f"UNREADABLE: {error}", False)
    return GateRow(criterion, outcome, outcome in accept)


def week0_status(root: Path, config_path: Path | None = None) -> tuple[bool, list[GateRow]]:
    config = _load(config_path or Path(root) / WEEK0_CONFIG)
    rows = [_row(Path(root), item["id"], list(item["accept"])) for item in config["required"]]
    return all(row.closed for row in rows), rows


def energize_refusals(
    root: Path,
    supervising_human: str | None,
    session_dir: Path | None = None,
    session_id: str | None = None,
    config_path: Path | None = None,
    *,
    tier: str = "week0",
) -> list[str]:
    """Reasons servo torque may not be enabled; an empty list means the preconditions hold."""
    if tier not in ("week0", "block1", "acceptance"):
        raise ValueError(f"unknown energize tier: {tier}")
    source = _load(config_path or Path(root) / WEEK0_CONFIG)
    config = source["energize" if tier == "week0" else tier]
    reasons = []
    if config.get("requires_all_week0"):
        for item in source["required"]:
            row = _row(Path(root), item["id"], list(item["accept"]))
            if not row.closed:
                reasons.append(f"{row.criterion}: {row.status}")
    if config.get("session_required") and (session_dir is None or not session_id):
        reasons.append("current-session S2 record and session id required")
    if not (supervising_human or "").strip():
        reasons.append("no supervising human named (S11)")
    for criterion in config["requires"]:
        row = _row(Path(root), criterion, ["PASS"])
        if not row.closed:
            reasons.append(f"{criterion}: {row.status}")
    if session_dir is not None:
        row = _row(Path(session_dir), config["session_record"], ["PASS"])
        if not row.closed:
            reasons.append(f"session {config['session_record']}: {row.status}")
        else:
            record = load_exit_record(exit_record_path(session_dir, config["session_record"]))
            if record.run_id != session_id:
                reasons.append(
                    f"session {config['session_record']}: run_id {record.run_id} != {session_id}"
                )
    return reasons


def require_energize(root: Path, supervising_human: str | None, **kwargs) -> None:
    reasons = energize_refusals(root, supervising_human, **kwargs)
    if reasons:
        raise EnergizeRefused("; ".join(reasons))
