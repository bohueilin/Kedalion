"""Prospective Table 9 open-loop replay specification (owner decision D-V)."""

from __future__ import annotations

from math import sqrt
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from kedalion.evidence.canonical import strict_json_loads
from kedalion.experiments.spec import Identifier
from kedalion.safety.units import RESOLUTION
from kedalion.sim.model import MOTORS

BODY_KEYS = tuple(
    f"{arm}_{joint}.pos" for arm in ("left", "right") for joint in MOTORS if joint != "gripper"
)
SessionId = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")]
Count = Annotated[int, Field(gt=0)]


def _resolved(value: str) -> str:
    label = value.casefold()
    if label.startswith("tbd") or label in {"todo", "not selected"}:
        raise ValueError("replace the placeholder with the owner's choice")
    return value


OwnerText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1), AfterValidator(_resolved)
]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, allow_inf_nan=False)


# Table 1.11 encoder step and D-V uniform quantization RMS. Owner chooses the headroom.
QUANTIZATION_RMS_DEG = 360 / RESOLUTION / sqrt(12)


class JointThreshold(_Strict):
    rms_deg: Annotated[float, Field(gt=QUANTIZATION_RMS_DEG)]
    basis: Literal["tracking_bound", "encoder_quantization", "tcp_tolerance"]
    reference: OwnerText


class ReplayResidualSpec(_Strict):
    """The v1 regime excludes grippers, contact, HOLD, clamp and commissioning intervals."""

    schema_id: Literal["kedalion.replay-residual-spec.v1"]
    spec_id: Annotated[Identifier, AfterValidator(_resolved)]
    decision_owner: OwnerText
    regime: Literal["free_space_no_object"]
    action_field: Literal["a_clamped"]
    state_field: Literal["q_follower"]
    recording_mode: Literal["TELEOP_RECORD", "SHADOW", "AUTONOMOUS_SUPERVISED"]
    register_profile: Literal["TELEOP", "AUTONOMOUS"]
    source_rule: OwnerText
    development_sessions: list[SessionId]
    held_out_sessions: Annotated[list[SessionId], Field(min_length=1)]
    segment_rule: OwnerText
    alignment_rule: OwnerText
    min_segment_ticks: Count
    min_held_out_sessions: Count
    min_held_out_segments: Count
    min_scored_ticks: Count
    thresholds: dict[str, JointThreshold]

    @model_validator(mode="after")
    def check_coverage(self) -> Self:
        required_profile = {"SHADOW": "TELEOP", "AUTONOMOUS_SUPERVISED": "AUTONOMOUS"}.get(
            self.recording_mode
        )
        if required_profile is not None and self.register_profile != required_profile:
            raise ValueError(f"{self.recording_mode} requires the {required_profile} profile")
        sessions = self.development_sessions + self.held_out_sessions
        if len(sessions) != len(set(sessions)):
            raise ValueError("session IDs must be unique within and across both splits")
        if self.min_held_out_sessions > len(self.held_out_sessions):
            raise ValueError("the held-out split cannot supply the minimum number of sessions")
        if self.thresholds.keys() != set(BODY_KEYS):
            raise ValueError("specify one threshold per body joint on each arm; exclude the jaw")
        return self


def load_draft(path: Path) -> ReplayResidualSpec:
    return ReplayResidualSpec.model_validate(strict_json_loads(path.read_bytes()))


def draft_template() -> dict:
    """Null and empty owner fields deliberately prevent freezing the blank template."""
    return {
        "schema_id": "kedalion.replay-residual-spec.v1",
        "spec_id": None,
        "decision_owner": None,
        "regime": "free_space_no_object",
        "action_field": "a_clamped",
        "state_field": "q_follower",
        "recording_mode": None,
        "register_profile": None,
        "source_rule": None,
        "development_sessions": [],
        "held_out_sessions": [],
        "segment_rule": None,
        "alignment_rule": None,
        "min_segment_ticks": None,
        "min_held_out_sessions": None,
        "min_held_out_segments": None,
        "min_scored_ticks": None,
        "thresholds": {
            key: {"rms_deg": None, "basis": None, "reference": None} for key in BODY_KEYS
        },
    }
