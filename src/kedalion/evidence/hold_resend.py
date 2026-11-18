"""Exact source schema and operation ordering for a timeout followed by a sparse HOLD write."""

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.evidence.sidecar_bus import MOTOR_NAMES

JOINTS = {f"{arm}_{name}.pos" for arm in ("left", "right") for name in MOTOR_NAMES}
FOLLOWUP = "replay_followup_hold_write"


def _goals(value):
    return (
        isinstance(value, dict)
        and value.keys() == JOINTS
        and all(type(x) in (float, int) and math.isfinite(x) for x in value.values())
    )


class _Resend(BaseModel):
    """The exact action-only record emitted when a HOLD follows an already logged timeout."""

    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)
    a_raw: dict[str, float]
    a_clamped: dict[str, float]
    clamped: list[str]
    flags: list[Literal["HOLD_FRAME_STALE"]]
    t_send_start: int = Field(ge=0)
    t_send_end: int = Field(ge=0)
    read_retry_count: dict[str, int]


def _attach_timeout_resend(previous, row, last_goal, *, allow_unknown_prior=False):
    resend = _Resend.model_validate(row)
    if (
        FOLLOWUP in previous
        or type(previous.get("tick")) is not int
        or not isinstance(previous.get("read_error"), str)
        or not previous["read_error"].startswith("TimeoutError:")
        or previous.get("flags") != ["READ_FAIL"]
        or previous.get("q_follower") is not None
        or previous.get("a_raw") != {}
        or previous.get("a_clamped") != {}
        or previous.get("t_send_end") is not None
        or previous.get("t_send_start") is not None
    ):
        raise ValueError("anonymous write is not immediately preceded by a failed timeout read")
    # Retrospective reports can count a structurally valid operation without proving its
    # relation to the prior target. The D-V study always requires the prior full goal.
    unknown_prior = last_goal is None and allow_unknown_prior
    if (
        resend.flags != ["HOLD_FRAME_STALE"]
        or not _goals(resend.a_clamped)
        or (not unknown_prior and (not _goals(last_goal) or resend.a_clamped != last_goal))
        or (resend.a_raw and resend.a_raw.keys() != JOINTS)
    ):
        raise ValueError("timeout follow-up must resend the previously observed complete HOLD goal")
    if resend.clamped != sorted(k for k, v in resend.a_raw.items() if v != resend.a_clamped[k]):
        raise ValueError("timeout follow-up clamp attribution differs from the retained actions")
    if (
        any(v < 0 for v in resend.read_retry_count.values())
        or resend.read_retry_count != previous.get("read_retry_count")
        or type(previous.get("t_bus_read_end")) is not int
        or not previous["t_bus_read_end"] <= resend.t_send_start <= resend.t_send_end
    ):
        raise ValueError("timeout follow-up retries or timestamps disagree with the failed read")
    previous[FOLLOWUP] = row


def observation_rows(rows, *, allow_unknown_prior=False):
    """Attach the single supported action-only record to its preceding durable failed read.

    SidecarRobot flushes a failed read immediately. GuardedRobot can then return its
    previous observation and resend its last goal. With no pending observation the
    older sender writes an anonymous action line and advances the tick counter again.
    The raw bytes remain bound to the study manifest.
    """
    observations = []
    last_goal = None
    for row in rows:
        if FOLLOWUP in row:
            raise ValueError("raw sidecar contains a reserved replay field")
        if "tick" in row:
            if observations and FOLLOWUP in observations[-1]:
                before = observations[-1]
                if (
                    type(row["tick"]) is not int
                    or row["tick"] <= before["tick"] + 1
                    or type(row.get("t_bus_read_start")) is not int
                    or row["t_bus_read_start"] < before[FOLLOWUP]["t_send_end"]
                ):
                    raise ValueError("next observation overlaps the timeout HOLD resend")
            if row.get("t_send_end") is not None:
                last_goal = row.get("a_clamped")
            observations.append(row)
            continue

        _attach_timeout_resend(
            observations[-1] if observations else {},
            row,
            last_goal,
            allow_unknown_prior=allow_unknown_prior,
        )
    return observations
