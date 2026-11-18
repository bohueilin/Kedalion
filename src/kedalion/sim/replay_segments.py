"""Select maximal eligible raw-sidecar segments for the D-V free-space replay.

The caller supplies one complete episode, its bound recording mode and the owner's
inclusive tick ranges annotated as free space without an object. A study loader also
supplies replay_state derived from the transition log. Host completion stamps order
operations. Gaps in the recorded tick IDs always break a segment.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field

from kedalion.sim.model import MOTORS

JOINTS = {f"{arm}_{name}.pos" for arm in ("left", "right") for name in MOTORS}
REPLIES = {f"{arm}/{name}" for arm in ("left", "right") for name in MOTORS}
# Sidecar v1 records this batch together (Table 2 addresses 62, 63 and 69).
TELEMETRY = {"Present_Temperature", "Present_Voltage", "Present_Current"}
PHASE = {"TELEOP_RECORD": "record", "SHADOW": "record", "AUTONOMOUS_SUPERVISED": "rollout"}
Raw = Mapping[str, Any]
Count = Annotated[int, Field(ge=0)]
Byte = Annotated[int, Field(ge=0, le=255)]


class _PollCadence(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    status: int = Field(gt=0)
    telemetry: int = Field(gt=0)


class _Tick(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)

    tick: Count
    episode_index: Count
    phase: str
    t_bus_read_start: Count
    t_bus_read_end: Count
    t_send_start: Count | None
    t_send_end: Count | None
    q_follower: dict[str, float] | None
    a_raw: dict[str, float]
    a_clamped: dict[str, float]
    clamped: list[str]
    flags: list[str]
    read_error: str | None
    status_byte: dict[str, Byte] | str | None
    packet_error: dict[str, Byte]
    telemetry: dict[str, dict[str, int] | str] | None
    poll_attempted: bool | None = None
    poll_cadence_ticks: _PollCadence | None = None
    replay_state: str | None = None
    replay_restart: bool = False

    def validate_operations(self) -> None:
        label = f"tick {self.tick}"
        if self.t_bus_read_end < self.t_bus_read_start:
            raise ValueError(f"{label}: observation read ends before it starts")
        if (self.q_follower is None) != (self.read_error is not None):
            raise ValueError(f"{label}: observation and read_error disagree")
        sent = self.t_send_end is not None
        if sent != (self.t_send_start is not None) or sent != bool(self.a_clamped):
            raise ValueError(f"{label}: send stamps and applied goals disagree")
        if not sent and self.a_raw:
            raise ValueError(f"{label}: suppressed tick has proposed goals")
        if sent and (
            self.q_follower is None
            or not self.t_bus_read_end <= self.t_send_start <= self.t_send_end
        ):
            raise ValueError(f"{label}: send must follow a completed read")
        if self.q_follower is not None and self.q_follower.keys() != JOINTS:
            raise ValueError(f"{label}: incomplete follower observation")
        if sent and self.a_clamped.keys() != JOINTS:
            raise ValueError(f"{label}: incomplete applied goals")
        if self.a_raw and self.a_raw.keys() != JOINTS:
            raise ValueError(f"{label}: incomplete proposed goals")
        changed = {
            k for k in self.a_raw.keys() & self.a_clamped if self.a_raw[k] != self.a_clamped[k]
        }
        if sorted(changed) != sorted(self.clamped):
            raise ValueError(f"{label}: changed goal keys disagree with clamped list")

    def exclusion(self, recording_mode: str) -> str | None:
        if self.read_error is not None or "READ_FAIL" in self.flags:
            return "failed_read"
        if isinstance(self.status_byte, str) or any(
            isinstance(register, str) for register in (self.telemetry or {}).values()
        ):
            return "bus_error"
        if any(self.packet_error.values()) or any((self.status_byte or {}).values()):
            return "bus_error"
        if self.t_send_end is None:
            return "no_send"
        has_status, has_telemetry = self.status_byte is not None, self.telemetry is not None
        has_poll = has_status or has_telemetry
        periods = self.poll_cadence_ticks
        if periods is not None:
            expected = self.tick % periods.status == 0, self.tick % periods.telemetry == 0
            if (has_status, has_telemetry) != expected or self.poll_attempted is None:
                return "incomplete_replies"
        elif self.tick == 0 and has_status != has_telemetry:
            # Both independent positive periods divide zero, even in legacy sidecars.
            return "incomplete_replies"
        if self.poll_attempted is not None and self.poll_attempted != has_poll:
            return "incomplete_replies"
        if self.telemetry is not None and self.telemetry.keys() != TELEMETRY:
            return "incomplete_replies"
        replies = [self.packet_error, *(self.telemetry or {}).values()]
        if self.status_byte is not None:
            replies.append(self.status_byte)
        if any(values.keys() != REPLIES for values in replies):
            return "incomplete_replies"
        if self.replay_state is not None and self.replay_state != recording_mode:
            return "outside_recording_state"
        if "PARK" in self.flags:
            return "park"
        if "PINCH_RELEASE" in self.flags:
            return "contact"
        if not self.a_raw or any(f.startswith("HOLD") or f == "NO_ACTION" for f in self.flags):
            return "hold"
        if "COMMISSIONING_FK" in self.flags:
            return "commissioning"
        if self.clamped or "SLEW_CLAMP" in self.flags or "CAGE_SLOW" in self.flags:
            return "clamped"
        if set(self.flags) - {"TRACKING_ERROR", "TEMP_WARN", "TEMP_NO_NEW_EPISODE"}:
            return "unrecognized_flags"
        return None


@dataclass
class EpisodeSegments:
    segments: list[list[Raw]]
    excluded: dict[str, int]
    missing_ticks: int


def _intervals(spans: Sequence[Sequence[int]]) -> list[tuple[int, int]]:
    if not isinstance(spans, (list, tuple)):
        raise ValueError("annotations must be a sequence of inclusive tick ranges")
    intervals = []
    previous = -1
    for span in spans:
        if not isinstance(span, (list, tuple)) or len(span) != 2:
            raise ValueError("each annotation needs an inclusive first and last tick")
        first, last = span
        if type(first) is not int or type(last) is not int or not previous < first <= last:
            raise ValueError("annotation ticks must be nonnegative, ordered and disjoint")
        previous = last
        intervals.append((first, last))
    return intervals


def segment_episode(
    rows: Sequence[Raw],
    recording_mode: str,
    free_space_ticks: Sequence[Sequence[int]],
    min_segment_ticks: int,
) -> EpisodeSegments:
    """Partition observed rows and count unobserved tick IDs separately.

    One primary exclusion is counted per discarded observed row. Space annotations only
    select candidates; invariant checks also run outside them. Recovered retries and
    pre-freeze log-only tracking errors can still yield a complete action and observation.
    """
    if recording_mode not in PHASE or not rows:
        raise ValueError("need a recognized recording mode and a nonempty raw episode")
    if type(min_segment_ticks) is not int or min_segment_ticks <= 0:
        raise ValueError("min_segment_ticks must be a positive integer")
    intervals = _intervals(free_space_ticks)
    endpoints = {n for interval in intervals for n in interval}
    index = 0
    segments: list[list[Raw]] = []
    excluded: Counter[str] = Counter()
    current: list[Raw] = []

    def close_segment() -> None:
        if len(current) >= min_segment_ticks:
            segments.append(current.copy())
        elif current:
            excluded["short_segment"] += len(current)
        current.clear()

    episode = None
    cadence = None
    previous_tick = previous_read = previous_end = -1
    missing = 0
    for raw in rows:
        row = _Tick.model_validate(raw)
        if row.poll_cadence_ticks is None and "poll_cadence_ticks" in raw:
            raise ValueError("explicit poll_cadence_ticks must name both positive periods")
        if episode is None:
            cadence = row.poll_cadence_ticks
        elif row.poll_cadence_ticks != cadence:
            raise ValueError("poll cadence or its evidence changes inside one episode")
        row.validate_operations()
        if row.phase != PHASE[recording_mode] or (
            episode is not None and row.episode_index != episode
        ):
            raise ValueError(
                f"tick {row.tick}: expected one episode of phase {PHASE[recording_mode]}"
            )
        episode = row.episode_index
        if row.tick <= previous_tick:
            raise ValueError(f"tick {row.tick}: tick IDs must increase in capture order")
        if row.t_bus_read_start < previous_end or row.t_bus_read_end <= previous_read:
            raise ValueError(f"tick {row.tick}: overlapping or nonincreasing operations")
        gap = row.tick - previous_tick - 1
        if gap or row.replay_restart:
            close_segment()
        missing += gap
        endpoints.discard(row.tick)
        while index < len(intervals) and row.tick > intervals[index][1]:
            index += 1
        annotated = index < len(intervals) and row.tick >= intervals[index][0]
        reason = row.exclusion(recording_mode) if annotated else "outside_annotation"
        if reason is None:
            current.append(raw)
        else:
            close_segment()
            excluded[reason] += 1
        # The older sidecar increments its counter when the anonymous HOLD resend is
        # flushed. The binding layer proves this extra source line belongs to the failed
        # read; it accounts for one id but supplies no additional observation.
        previous_tick = row.tick + int("replay_followup_hold_write" in raw)
        previous_read = row.t_bus_read_end
        previous_end = row.t_send_end if row.t_send_end is not None else row.t_bus_read_end
    if endpoints:
        raise ValueError(f"annotation endpoints are absent from this episode: {sorted(endpoints)}")
    close_segment()
    return EpisodeSegments(segments, dict(excluded), missing)
