"""Verdict vocabularies and the finding record shared by Gate 1 and Gate 2.

Gate1Verdict copies Hermes@5c44823 src/hermes/domain/enums.py:6-12; Gate2Verdict copies the
Hephaestus@73b3111 DESIGN.md:104-107 vocabulary; Severity copies the values of Hermes
enums.py:57-71.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Gate1Verdict(StrEnum):
    PASS = "PASS"
    CONDITIONAL = "CONDITIONAL"
    HOLD = "HOLD"
    INVALID_EVIDENCE = "INVALID_EVIDENCE"


class Gate2Verdict(StrEnum):
    PROVEN = "PROVEN"
    NOT_PROVEN = "NOT_PROVEN"
    CONDITIONAL = "CONDITIONAL"
    INVALID_EVIDENCE = "INVALID_EVIDENCE"


class Severity(StrEnum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class Finding(BaseModel):
    """One gate observation. The id is a dotted lowercase name such as `evidence.integrity`."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)*$")
    severity: Severity
    message: str = Field(min_length=1)
