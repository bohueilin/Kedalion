"""Bind sparse HOLD resends and terminal release failures to their original failed reads."""

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.evidence.sidecar_bus import MOTOR_NAMES

JOINTS = {f"{arm}_{name}.pos" for arm in ("left", "right") for name in MOTOR_NAMES}
FOLLOWUP = "replay_followup_hold_write"
TERMINAL = "replay_terminal_after_read"


def _goals(value):
    return (
        isinstance(value, dict)
        and value.keys() == JOINTS
        and all(type(x) in (float, int) and math.isfinite(x) for x in value.values())
    )


class _ReadIdentity(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    phase: Literal["rollout"]
    episode_index: int = Field(ge=0)
    tick: int = Field(ge=0)


class _RolloutRead(_ReadIdentity):
    """Feed marks observed after the failed read was written to disk."""

    refill_attempted: bool
    refill_requested: bool
    chunk_arrived: bool
    policy_chunk_seq: int | None = Field(gt=0)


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
    rollout_read: _RolloutRead | None = None


class _TerminalAfterRead(BaseModel):
    """A release callback returned or raised after the failed read had been persisted."""

    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)
    kind: Literal["terminal_after_read"]
    rollout_read: _RolloutRead | _ReadIdentity
    release_error: str | None = Field(min_length=1)
    release_confirmed: bool = False  # legacy companions always recorded a callback failure
    selected_proposal: dict[str, float]
    flags: list[str]
    t_terminal_ns: int = Field(ge=0)
    t_send_start: None
    t_send_end: None
    a_raw: dict
    a_clamped: dict
    clamped: list
    read_retry_count: dict[str, int]
    release_retry_count: dict[str, int]


def _attach_terminal(previous, row, last_goal):
    terminal = _TerminalAfterRead.model_validate(row)
    ref = terminal.rollout_read
    off = {"TORQUE_OFF_IDLE", "TORQUE_OFF_PARKED", "TORQUE_OFF_E_STOP_ACTIVE"}
    if (
        FOLLOWUP in previous
        or type(previous.get("tick")) is not int
        or previous["tick"] != ref.tick
        or previous.get("phase") != ref.phase
        or type(previous.get("episode_index")) is not int
        or previous["episode_index"] != ref.episode_index
        or previous.get("flags") != ["READ_FAIL"]
        or not isinstance(previous.get("read_error"), str)
        or not previous["read_error"]
        or previous.get("a_clamped") != {}
        or previous.get("a_raw") != {}
        or any(
            key not in previous or previous[key] is not None
            for key in ("q_follower", "t_send_end", "t_send_start")
        )
        or type(previous.get("t_bus_read_start")) is not int
        or type(previous.get("t_bus_read_end")) is not int
        or not 0
        <= previous["t_bus_read_start"]
        <= previous["t_bus_read_end"]
        <= terminal.t_terminal_ns
    ):
        raise ValueError("terminal disposition differs from its preceding failed observation")
    decorations = {"TEMP_WARN", "TEMP_NO_NEW_EPISODE", "PINCH_RELEASE", "TRACKING_ERROR"}
    expected_flags = off | decorations | {"TORQUE_RELEASE_UNCONFIRMED"}
    if (
        terminal.a_raw
        or terminal.a_clamped
        or terminal.clamped
        or terminal.flags != sorted(set(terminal.flags))
        or not set(terminal.flags) <= expected_flags
        or len(set(terminal.flags) & off) != 1
        or ("TORQUE_RELEASE_UNCONFIRMED" in terminal.flags) == terminal.release_confirmed
        or (terminal.release_error is None) != terminal.release_confirmed
        or terminal.read_retry_count != previous.get("read_retry_count")
        or not all(type(v) is int and v >= 0 for v in previous["read_retry_count"].values())
        or terminal.read_retry_count.keys() != terminal.release_retry_count.keys()
        or any(v < 0 for v in terminal.release_retry_count.values())
        or not terminal.selected_proposal.keys() <= JOINTS
        or (isinstance(ref, _RolloutRead) and ref.refill_requested and not ref.refill_attempted)
    ):
        raise ValueError("invalid terminal release disposition")
    if isinstance(ref, _RolloutRead) and (
        (ref.policy_chunk_seq is None) != (not terminal.selected_proposal)
        or (
            terminal.selected_proposal
            and last_goal
            and terminal.selected_proposal.keys() != last_goal.keys()
        )
    ):
        raise ValueError("terminal proposal shape differs from the selected queue or prior target")
    previous[TERMINAL] = row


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
    if "rollout_read" in row:
        ref = resend.rollout_read
        if (
            ref is None
            or previous.get("phase") != ref.phase
            or type(previous.get("episode_index")) is not int
            or previous["episode_index"] != ref.episode_index
            or previous["tick"] != ref.tick
            or (ref.refill_requested and not ref.refill_attempted)
        ):
            raise ValueError("rollout HOLD write differs from the preceding failed read or request")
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
    """Attach a timeout resend or a terminal release failure to its durable failed read.

    SidecarRobot flushes a failed read immediately. GuardedRobot can then return its
    previous observation and resend its last goal. The separate action line advances
    the writer's tick counter again. A rollout feed can identify its parent read and
    queue selection in rollout_read. Earlier sources have only the operation ordering,
    prior goal and timestamps. A terminal failure must be the last operation in the file.
    """
    observations = []
    last_goal = None
    release_confirmed = False
    for row in rows:
        if observations and TERMINAL in observations[-1]:
            terminal = observations[-1][TERMINAL]
            if not terminal.get("release_confirmed"):
                raise ValueError("additional rows after an interrupted terminal release")
            if (
                type(row.get("tick")) is not int
                or row["tick"] != observations[-1]["tick"] + 2
                or type(row.get("t_bus_read_start")) is not int
                or row["t_bus_read_start"] < terminal["t_terminal_ns"]
            ):
                raise ValueError("next observation overlaps the confirmed release")
        if FOLLOWUP in row or TERMINAL in row:
            raise ValueError("raw sidecar contains a reserved replay field")
        if row.get("kind") == "terminal_after_read":
            if release_confirmed:
                raise ValueError("another callback disposition follows a confirmed release")
            _attach_terminal(observations[-1] if observations else {}, row, last_goal)
            release_confirmed = row.get("release_confirmed", False)
            continue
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
