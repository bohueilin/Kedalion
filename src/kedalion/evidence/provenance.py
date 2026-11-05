"""Hardware bundle provenance (design 3.8, 3.9, 4.8), without hardware imports.

Adapters capture this packet at execution. Bundle assembly consumes those stored
bytes; it does not substitute the assembler's environment or authorization.
"""

from __future__ import annotations

import json
import platform
import subprocess
from pathlib import Path

import yaml

from kedalion.evidence.bundle import MANIFEST, SHA256SUMS, VERDICT, seal_bundle, verify_bundle
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.evidence.scope import scope_payload
from kedalion.evidence.trace import write_chain
from kedalion.evidence.trust import HwSession, TrustState

RECORDS = (
    "S2-01-estop-session",
    "S7-01-register-readback",
    "8e-row4-01-deadline-watchdog",
    "8e-row5-01-camera-freeze",
)


def _file(path: Path):
    if not path.is_file():
        return None
    data = path.read_bytes()
    return {"sha256": sha256_hex(data), "value": yaml.safe_load(data)}


def _git(root: Path, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def capture(
    root: Path, session: Path, session_id: str, authorization: dict, versions: dict
) -> dict:
    """Snapshot files and explicit adapter versions; missing artifacts stay null."""
    auth = HwSession.model_validate_json(json.dumps(authorization))
    configs = {}
    for path in sorted((root / "configs").rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            value = yaml.safe_load(data) if path.suffix in (".yaml", ".yml", ".json") else None
            # Preserve the source key as well as a common version projection; Gate 1,
            # Gate 2 and the structural configs use different version field names.
            version_fields = {
                k: value[k]
                for k in (
                    "config_version",
                    "qa_gate_version",
                    "gate_thresholds_version",
                    "schema_version",
                )
                if isinstance(value, dict) and k in value
            }
            configs[path.relative_to(root).as_posix()] = {
                "sha256": sha256_hex(data),
                "config_version": next(iter(version_fields.values()), None),
                "version_fields": version_fields,
            }
    top = _git(root, "rev-parse", "--show-toplevel")
    local = top is not None and Path(top).resolve() == root.resolve()
    return {
        "session_id": session_id,
        "authorization": auth.model_dump(mode="json"),
        "env": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "repo_commit": _git(root, "rev-parse", "HEAD") if local else None,
            "dirty": bool(_git(root, "status", "--porcelain")) if local else None,
            "lerobot": versions.get("lerobot"),
            "torch": versions.get("torch"),
            "scope": scope_payload(),
        },
        "hardware_snapshot": {
            "records": {name: _file(session / "exit" / f"{name}.json") for name in RECORDS},
            "register_readback": {
                p.name: _file(p) for p in sorted((session / "registers").glob("*.json"))
            },
            "photometric_lock": _file(session / "photometric_lock.json"),
            "usb_map": _file(root / "configs/robots/ports.yaml"),
            "calibration_manifest": _file(root / "calibration/manifest.json"),
            "configs": configs,
            "operator": auth.operator,
            "supervising_human": auth.supervising_human,
        },
    }


def seal_hardware_bundle(bundle: Path, gate, steps: list[dict], packets: dict) -> dict:
    """Seal, verify, then bind the verified trust projection and re-seal with a pure gate.

    Each launch slot retains its own HW_SESSION, even when an evaluation spans sessions.
    The integrity assertion is made only after verification and is checked again on the
    final bytes. No gate callback mutates the bundle.
    """
    if not packets:
        raise ValueError("hardware provenance is missing")
    for field, name in (("env", "env.json"), ("hardware_snapshot", "hardware_snapshot.json")):
        (bundle / name).write_bytes(canonical_json_line({k: p[field] for k, p in packets.items()}))

    def write_trust(verdict, integrity):
        states = {}
        for key, packet in packets.items():
            auth = HwSession.model_validate_json(json.dumps(packet["authorization"]))
            state = TrustState(
                gate_verdict=verdict,
                evidence_integrity=integrity,
                authorization=auth,
                scope="HW_LAB_SUPERVISED",
            )
            states[key] = {
                "session_id": packet["session_id"],
                "trust": state.model_dump(mode="json"),
            }
        (bundle / "trust.json").write_bytes(canonical_json_line(states))
        inputs = [
            {"step": "provenance", "file": name, "sha256": sha256_hex((bundle / name).read_bytes())}
            for name in ("env.json", "hardware_snapshot.json", "trust.json")
        ]
        write_chain(bundle / "steps.jsonl", [*steps, *inputs])

    write_trust("INVALID_EVIDENCE", "UNVERIFIED")
    result = seal_bundle(bundle, gate)
    if verify_bundle(bundle):
        raise ValueError("hardware bundle integrity failed")
    (bundle / "steps.jsonl").unlink()  # replace only this call's provisional chain
    write_trust(result["verdict"], "INTERNALLY_CONSISTENT")
    for name in (MANIFEST, SHA256SUMS, VERDICT):
        (bundle / name).unlink()  # only the provisional seal produced above
    final = seal_bundle(bundle, gate)
    if final != result or verify_bundle(bundle):
        raise ValueError("hardware trust projection changed the gate or failed verification")
    return final
