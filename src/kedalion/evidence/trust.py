"""Trust state carried by every bundle (design 3.8; appendix Table 8f).

Field order is part of the contract. The last five fields are Hermes' five frozen trust
dimensions in Hermes' order (Hermes@5c44823 src/hermes/review/models.py:905-944);
the departures (authorization, scope, two added dimensions) are listed in
docs/contracts/CONTRACT_PARITY.md.
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

_UTC = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$"
_SHA256 = r"^[0-9a-f]{64}$"
Name = Annotated[str, Field(min_length=1, max_length=128)]
GateVerdict = Literal["PROVEN", "NOT_PROVEN", "CONDITIONAL", "INVALID_EVIDENCE"]
EvidenceIntegrity = Literal["INTERNALLY_CONSISTENT", "INVALID_EVIDENCE", "UNVERIFIED"]

#: Hermes' (dimension -> category) table, Hermes order (models.py:919-925).
TRUST_CATEGORIES: dict[str, str] = {
    "authenticity": "AUTHENTICITY",
    "authorization": "ASSUMPTION",
    "deployment_permission": "RESIDUAL_RISK",
    "scope": "ASSUMPTION",
    "authoritative_status": "ASSUMPTION",
}


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class NotIssued(_Frozen):
    """No human has authorized a hardware session for this bundle."""

    kind: Literal["NOT_ISSUED"] = "NOT_ISSUED"


class HwSession(_Frozen):
    """A human-issued authorization for exactly one supervised hardware session."""

    kind: Literal["HW_SESSION"] = "HW_SESSION"
    issued_by: Name
    operator: Name
    supervising_human: Name
    issued_at: Annotated[str, Field(pattern=_UTC)]
    expires_at: Annotated[str, Field(pattern=_UTC)]
    task: Name
    ic_set: Annotated[tuple[Name, ...], Field(min_length=1)]
    checkpoint_digest: Annotated[str, Field(pattern=_SHA256)]

    @model_validator(mode="after")
    def _expires_after_issue(self) -> Self:
        # Fixed-width UTC strings compare in time order.
        if self.expires_at <= self.issued_at:
            raise ValueError("expires_at must be later than issued_at")
        return self


class TrustState(_Frozen):
    """Seven trust dimensions, in Table 8f order, each exactly once."""

    gate_verdict: GateVerdict
    evidence_integrity: EvidenceIntegrity
    authenticity: Literal["NOT_AUTHENTICATED"] = "NOT_AUTHENTICATED"
    authorization: Annotated[NotIssued | HwSession, Field(discriminator="kind")] = NotIssued()
    deployment_permission: Literal["NONE"] = "NONE"
    scope: Literal["SIMULATION_ONLY", "HW_LAB_SUPERVISED"]
    authoritative_status: Literal["NOT_DEFINED"] = "NOT_DEFINED"

    @model_validator(mode="after")
    def _no_claim_exceeds_evidence(self) -> Self:
        if (
            self.gate_verdict != "INVALID_EVIDENCE"
            and self.evidence_integrity != "INTERNALLY_CONSISTENT"
        ):
            raise ValueError(
                "only INVALID_EVIDENCE may stand on evidence that is not INTERNALLY_CONSISTENT"
            )
        if (self.scope == "HW_LAB_SUPERVISED") != isinstance(self.authorization, HwSession):
            raise ValueError(
                "scope HW_LAB_SUPERVISED requires an HW_SESSION authorization, "
                "and HW_SESSION requires scope HW_LAB_SUPERVISED"
            )
        return self
