"""Pooled per-joint errors on held-out, open-loop free-space predictions (Table 9)."""

import math
from collections.abc import Mapping
from dataclasses import dataclass

from kedalion.sim.replay_residual_spec import BODY_KEYS, ReplayResidualSpec


@dataclass
class _Squares:
    """Scale by the largest residual before squaring to avoid overflow or underflow."""

    scale: float = 0.0
    total: float = 0.0

    def combine(self, scale: float, squares: float) -> None:
        if scale > self.scale:
            self.total = self.total * (self.scale / scale) ** 2 + squares
            self.scale = scale
        elif self.scale:
            self.total += squares * (scale / self.scale) ** 2

    def rms(self, count: int) -> float:
        return self.scale * math.sqrt(self.total / count)


def _number(frame, key):
    value = frame.get(key) if isinstance(frame, Mapping) else None
    if type(value) not in (int, float):
        raise ValueError(f"missing or invalid replay coordinate {key}")
    try:
        finite = math.isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        raise ValueError(f"non-finite replay coordinate {key}")
    return value


class ResidualScores:
    def __init__(self, spec: ReplayResidualSpec):
        self.spec = spec
        self._squares = {key: _Squares() for key in BODY_KEYS}
        self._scored_ticks = 0
        self._segments = []
        self._last_tick = {}

    def add_segment(self, session_id, episode_index, rows, predictions) -> None:
        """Add one ordered segment. Initialization is never a scored prediction."""
        if session_id not in self.spec.held_out_sessions:
            raise ValueError("replay residuals require a declared held-out session")
        if type(episode_index) is not int or episode_index < 0:
            raise ValueError("invalid episode index")
        if len(rows) != len(predictions) or len(rows) < max(2, self.spec.min_segment_ticks):
            raise ValueError("unaligned or insufficient observed and predicted segment lengths")
        episode = (session_id, episode_index)
        first = rows[0]["tick"]
        if type(first) is not int or first < 0 or first <= self._last_tick.get(episode, -1):
            raise ValueError("invalid or overlapping segment order")
        local = {key: _Squares() for key in BODY_KEYS}
        for offset, (row, predicted) in enumerate(zip(rows, predictions, strict=True)):
            if type(row.get("tick")) is not int or row["tick"] != first + offset:
                raise ValueError("non-contiguous replay segment")
            if offset == 0:
                continue
            for key, squares in local.items():
                error = abs(_number(predicted, key) - _number(row.get("q_follower"), key))
                if not math.isfinite(error):
                    raise ValueError(f"unrepresentable replay residual for {key}")
                squares.combine(error, 1.0)

        count = len(rows) - 1
        for key, squares in local.items():
            self._squares[key].combine(squares.scale, squares.total)
        self._scored_ticks += count
        self._last_tick[episode] = first + count
        self._segments.append(
            {
                "session_id": session_id,
                "episode_index": episode_index,
                "first_tick": first,
                "last_tick": first + count,
                "scored_ticks": count,
            }
        )

    def report(self) -> dict:
        counts = {
            "held_out_sessions": len({session for session, _ in self._last_tick}),
            "segments": len(self._segments),
            "scored_ticks": self._scored_ticks,
        }
        minima = {
            "held_out_sessions": self.spec.min_held_out_sessions,
            "segments": self.spec.min_held_out_segments,
            "scored_ticks": self.spec.min_scored_ticks,
        }
        unmet = [key for key in minima if counts[key] < minima[key]]
        joints = {}
        for key, squares in self._squares.items():
            rms = squares.rms(self._scored_ticks) if self._scored_ticks else None
            threshold = self.spec.thresholds[key].rms_deg
            joints[key] = {
                "rms_deg": rms,
                "threshold_deg": threshold,
                "within": rms <= threshold if rms is not None else None,
            }
        outcome = (
            "INSUFFICIENT_EVIDENCE"
            if unmet
            else ("PASS" if all(j["within"] for j in joints.values()) else "FAIL")
        )
        return {
            "outcome": outcome,
            "counts": counts,
            "minima": minima,
            "unmet_minima": unmet,
            "joints": joints,
            "segments": list(self._segments),
        }
