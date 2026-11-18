"""Capture execution provenance; dependency versions are supplied to the core writer."""

from __future__ import annotations

import json
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from kedalion.bringup.eval_bundle import utc_now
from kedalion.evidence.canonical import canonical_json_line
from kedalion.evidence.provenance import capture
from kedalion.evidence.trust import HwSession


def validate_authorization(
    authorization: dict, human: str, checkpoint: str, *, task: str | None = None
) -> HwSession:
    auth = HwSession.model_validate_json(json.dumps(authorization))
    if not auth.issued_at <= utc_now() < auth.expires_at:
        raise ValueError("HW_SESSION is outside its authorization interval")
    if auth.supervising_human != human or auth.checkpoint_digest != checkpoint:
        raise ValueError("HW_SESSION human/checkpoint differs from execution")
    if task is not None and auth.task != task:
        raise ValueError("HW_SESSION task differs from execution")
    return auth


def write_session_provenance(
    root: Path,
    session: Path,
    session_id: str,
    authorization: dict,
    human: str,
    checkpoint: str,
    *,
    task: str | None = None,
) -> dict:
    auth = validate_authorization(authorization, human, checkpoint, task=task)
    versions = {}
    for package in ("lerobot", "torch"):
        try:
            versions[package] = version(package)
        except PackageNotFoundError:
            versions[package] = None
    from kedalion.sim.engine import engine_record

    packet = capture(root, session, session_id, authorization, versions)
    packet["env"]["engine"] = engine_record()
    packet["captured_at_utc"] = utc_now()
    if not auth.issued_at <= packet["captured_at_utc"] < auth.expires_at:
        raise ValueError("HW_SESSION is outside its authorization interval at capture")
    (session / "provenance.json").write_bytes(canonical_json_line(packet))
    return packet
