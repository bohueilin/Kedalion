"""Follower reply coverage in the two-bus raw sidecar (appendix Tables 2 and 6)."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

# LeRobot SO-101 motor names in so101.xml joint order (Table 9).
MOTOR_NAMES = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")
REPLIES = {f"{arm}/{motor}" for arm in ("left", "right") for motor in MOTOR_NAMES}
TELEMETRY = {"Present_Temperature", "Present_Voltage", "Present_Current"}
Byte = Annotated[int, Field(ge=0, le=255)]


class PollCadence(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    status: int = Field(gt=0)
    telemetry: int = Field(gt=0)


class RawBusEvidence(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)

    tick: int = Field(ge=0)
    status_byte: dict[str, Byte] | str | None
    packet_error: dict[str, Byte]
    telemetry: dict[str, dict[str, int] | str] | None
    poll_attempted: bool | None = None
    poll_cadence_ticks: PollCadence | None = None

    def coverage_error(self) -> str | None:
        """An exhausted register read is recorded evidence of failure, even without values."""
        has_status, has_telemetry = self.status_byte is not None, self.telemetry is not None
        if self.poll_cadence_ticks is not None:
            cadence = self.poll_cadence_ticks
            expected = self.tick % cadence.status == 0, self.tick % cadence.telemetry == 0
            if (has_status, has_telemetry) != expected:
                return "Status/telemetry presence disagrees with the recorded polling cadence"
            if self.poll_attempted is None:
                return "missing poll_attempted"
        elif self.tick == 0 and has_status != has_telemetry:
            # Both independent positive periods divide zero, even in legacy sidecars.
            return "missing tick-zero poll group"
        if self.poll_attempted is not None and self.poll_attempted != (has_status or has_telemetry):
            return "poll_attempted disagrees with recorded register polls"
        if self.telemetry is not None and self.telemetry.keys() != TELEMETRY:
            return "incomplete telemetry register batch"
        replies = {"packet_error": self.packet_error, "Status": self.status_byte}
        replies.update(self.telemetry or {})
        for register, values in replies.items():
            if isinstance(values, dict) and values.keys() != REPLIES:
                return f"{register}: incomplete bimanual motor reply set"
        return None
