"""D-I promotion latency from a sealed AUTONOMOUS-profile hold-still stub bench.

This commissioning procedure uses TELEOP_RECORD with the AUTONOMOUS register/cap
profile, cage, pedal and PolicyFeed. It never loads a learned policy or manufactures
an ARMED promotion permission. SHADOW remains the divergence/envelope source.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import sha256_hex
from kedalion.evidence.trust import HwSession
from kedalion.experiments.spec import Sha256, UtcTimestamp
from kedalion.gates.promotion import TickRecord

POLICY = "kedalion.bringup.policy_link:hold_still"
NS_PER_MS = 1_000_000  # unit conversion


class Execution(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    session_id: str
    task: str
    captured_at_utc: UtcTimestamp
    provenance_sha256: Sha256


class BenchRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    schema_version: Literal[1]
    profile: Literal["AUTONOMOUS"]
    supervisor_state: Literal["TELEOP_RECORD"]
    policy: Literal["kedalion.bringup.policy_link:hold_still"]
    time_constraint: Literal[True]
    execution: Execution
    sidecar_sha256: Sha256
    ticks: list[TickRecord]


def latency_rows(rows: list[dict]) -> list[dict]:
    """Keep every captured tick; failed or discontinuous captures cannot be promoted."""
    result = []
    for i, row in enumerate(rows):
        start, end = row["t_loop_start"], row["t_send_end"]
        if (
            row["tick"] != i
            or type(start) is not int
            or type(end) is not int
            or start < 0
            or end < start
        ):
            raise ValueError("loop-bench tick sequence/timestamps are invalid")
        if row.get("read_error") or any(
            f.startswith(("HOLD", "READ_FAIL", "PARK", "COMMISSIONING_FK")) for f in row["flags"]
        ):
            raise ValueError("loop-bench contains a failed/held/commissioning-reduced tick")
        result.append(
            dict(
                tick=i,
                l_loop_ms=(end - start) / NS_PER_MS,
                shadow_divergence=False,
                source="AUTONOMOUS_LOOP_BENCH",
            )
        )
    if not result:
        raise ValueError("loop-bench has no ticks")
    return result


def load_bench(evidence: Path) -> tuple[dict, dict]:
    """Verify bytes, permission binding and re-derived latency before bundle creation."""
    evidence = Path(evidence)
    if verify_bundle(evidence):
        raise ValueError("loop-bench evidence does not verify")
    record = BenchRecord.model_validate_json((evidence / "loop_bench.json").read_bytes())
    raw = (evidence / "provenance.json").read_bytes()
    packet = json.loads(raw)
    auth = HwSession.model_validate_json(json.dumps(packet["authorization"]))
    execution = record.execution
    captured = datetime.fromisoformat(execution.captured_at_utc)
    if not (
        execution.provenance_sha256 == sha256_hex(raw)
        and execution.session_id == packet["session_id"]
        and execution.task == auth.task
        and execution.captured_at_utc == packet["captured_at_utc"]
        and datetime.fromisoformat(auth.issued_at)
        <= captured
        < datetime.fromisoformat(auth.expires_at)
    ):
        raise ValueError("loop-bench provenance/authorization differs from capture")
    side = (evidence / "sidecar.jsonl").read_bytes()
    ticks = latency_rows([json.loads(line) for line in side.splitlines()])
    data = record.model_dump(mode="json")
    if record.sidecar_sha256 != sha256_hex(side) or data["ticks"] != ticks:
        raise ValueError("loop-bench sidecar/latency differs from captured bytes")
    return data, packet
