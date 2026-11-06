"""Exit-criterion records: one append-only JSON file per measured Week-0 / Block-1 criterion.

A record states what was measured, against which threshold and source, and binds the
measurement to an evidence directory through the SHA-256 of its SHA256SUMS file and the
exit code of tools/verify_bundle.py. The outcome is derived, never typed by hand.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex

EXIT_DIR = "exit"
TBD = "TBD-measure"
CRITERION_PATTERN = (
    r"^(?:block1-00a-pose-source-bench|block1-00b-payload-gate|"
    r"(?:week0|block1|S(?:[1-9]|1[0-4])|8e-row(?:[1-9]|10))-[0-9]{2}-[a-z0-9]+(?:-[a-z0-9]+)*)$"
)
# Run-id pattern copied from Hermes artifacts.py:64 (recorded in docs/contracts/CONTRACT_PARITY.md).
RUN_ID_PATTERN = r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$"
LABEL_PATTERN = r"^(doc-stated|computed|experience|unverified|TBD-measure)( .+)?$"
SHA256_PATTERN = r"^[0-9a-f]{64}$"
UTC_PATTERN = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$"

Outcome = Literal["PASS", "FAIL", "RECORDED", "INVALID_EVIDENCE"]


class ExitRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)

    criterion: str = Field(pattern=CRITERION_PATTERN)
    threshold: float | Literal["TBD-measure"]
    unit: str = Field(min_length=1, max_length=32)
    label: str = Field(pattern=LABEL_PATTERN)
    measured_value: float
    measurements: dict[str, list[float]] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    run_id: str = Field(pattern=RUN_ID_PATTERN)
    sha256sums_digest: str = Field(pattern=SHA256_PATTERN)
    verifier_exit_code: int
    comparator: Literal["<=", ">=", "==", "record"] = "record"
    supervising_human: str | None = None
    recorded_at_utc: str | None = Field(default=None, pattern=UTC_PATTERN)

    @model_validator(mode="after")
    def _consistent(self) -> ExitRecord:
        tbd = self.threshold == TBD
        if tbd != self.label.startswith(TBD):
            raise ValueError("threshold TBD-measure and label TBD-measure must appear together")
        if tbd and self.comparator != "record":
            raise ValueError("a TBD-measure threshold needs comparator 'record'")
        hardware = self.criterion.startswith(("S", "8e-row"))
        if hardware and not (self.supervising_human or "").strip():
            raise ValueError("S-id and 8e-row records must name the supervising human (S11)")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def outcome(self) -> Outcome:
        if self.verifier_exit_code != 0:
            return "INVALID_EVIDENCE"
        if self.comparator == "record" or self.threshold == TBD:
            return "RECORDED"
        threshold = float(self.threshold)
        passed = {
            "<=": self.measured_value <= threshold,
            ">=": self.measured_value >= threshold,
            "==": self.measured_value == threshold,
        }[self.comparator]
        return "PASS" if passed else "FAIL"


def exit_record_path(root: Path, criterion: str) -> Path:
    return Path(root) / EXIT_DIR / f"{criterion}.json"


def write_exit_record(dir: Path, record: ExitRecord) -> Path:
    """Write <dir>/exit/<criterion>.json. A PASS is final; any other earlier record is kept
    under exit/superseded/<criterion>--<k>.json (never deleted) before the new one is written."""
    if record.criterion == "block1-00-eem-freeze":
        for criterion in ("block1-00a-pose-source-bench", "block1-00b-payload-gate"):
            dependency = exit_record_path(dir, criterion)
            if not dependency.is_file() or load_exit_record(dependency).outcome != "PASS":
                raise ValueError(f"EEM freeze requires PASS {criterion}")
    path = exit_record_path(dir, record.criterion)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if load_exit_record(path).outcome == "PASS":
            raise FileExistsError(f"{path.name} already PASS; a passed row is final")
        superseded = path.parent / "superseded"
        superseded.mkdir(exist_ok=True)
        k = len(list(superseded.glob(f"{record.criterion}--*.json"))) + 1
        path.rename(superseded / f"{record.criterion}--{k}.json")
    payload = canonical_json_bytes(record.model_dump(mode="json")) + b"\n"
    with path.open("xb") as handle:
        handle.write(payload)
    return path


def load_exit_record(path: Path) -> ExitRecord:
    """Parse a record and re-derive its outcome; a stored outcome that disagrees is rejected."""
    path = Path(path)
    data = json.loads(path.read_bytes())
    stored = data.pop("outcome", None)
    record = ExitRecord.model_validate(data)
    if stored != record.outcome:
        raise ValueError(f"{path.name}: stored outcome {stored!r} != derived {record.outcome!r}")
    if path.name != f"{record.criterion}.json":
        raise ValueError(f"{path.name}: file name does not match criterion {record.criterion}")
    return record


def sha256sums_digest(evidence_dir: Path) -> str:
    """SHA-256 of the evidence directory's GNU-format SHA256SUMS file (must exist)."""
    return sha256_hex((Path(evidence_dir) / "SHA256SUMS").read_bytes())
