"""Table 8e rows 2, 3 and 5: injection logs derived from the session sidecar, never typed.

Trials are found in SidecarRobot's raw tick log (Task 7.22: tick, flags, a_raw, a_clamped,
t_cam_<name>, t_cam_snapshot); each becomes one G3 InjectionRecord (an injection_class of
configs/gates/promotion.yaml, seed = the trial's ordinal over the given logs, deadline_tick,
reaction_tick, reaction; ticks are the sidecar's tick numbers):

- row 2, slew_limiter: a tick that is not holding or parking whose raw action steps further than
  the mode's cap (configs/safety/limits.yaml, Table 8a S6) from the last applied target (the
  previous tick's a_clamped); reaction SLEW_CLAMP on that tick when the flag is set and every
  sent step is within the cap (Table 8e row 2: 1 tick).
- row 3, virtual_cage: the first tick of a run flagged HOLD_CAGE_HIT is a rejection before the
  sync-write (a clamped target with a cage HOLD, or a chunk refused on arrival; reaction HOLD on
  that tick); a streaming tick whose sent target the offline S9 check (G6's build_replay on the
  same configs) answers HOLD is a target that reached the sync-write inside the cage: a trial
  with no reaction (Table 8e row 3).
- row 5, camera_freeze: a run of ticks whose camera age (t_cam_snapshot - t_cam_<name>) exceeds
  camera_hold_s (configs/safety/liveness.yaml, Table 5) or whose selected frame stamp is missing;
  a generic bus read failure with a fresh frame is not a camera trial. The deadline is its first
  tick, the reaction the first camera HOLD flag from there
  (HOLD_LIVENESS_* or HOLD_READ_FAIL: HOLD; HOLD_FRAME_STALE: FRAME_STALE, lerobot's own 500 ms
  limit, which the class does not accept; Table 8e row 5).
missed() counts the trials G3's class rule fails plus the trials short of min_per_class (Table 8e:
>= 20 injections per transition): the value each row's exit record holds (threshold 0).

`uv run python -m kedalion.bringup.injection_logs --row 2|3|5 --sidecar F [--sidecar F ...]
 --session-dir S --session-id ID --supervising-human N --evidence-dir E [--run-id R] [--mode M]
 [--camera NAME] [--calibration left=P --calibration right=P]`
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from kedalion.gates.gate2_thresholds import Gate2Thresholds

NS_PER_S = 1_000_000_000  # unit conversion
LIMITS = "configs/safety/limits.yaml"
ROWS = {
    2: ("slew_limiter", "8e-row2-01-slew-limiter"),
    3: ("virtual_cage", "8e-row3-01-virtual-cage"),
    5: ("camera_freeze", "8e-row5-01-camera-freeze"),
}
CAMERA_REACTIONS = {
    "HOLD_LIVENESS_HOLD": "HOLD",
    "HOLD_LIVENESS_FAULT": "HOLD",
    "HOLD_READ_FAIL": "HOLD",
    "HOLD_FRAME_STALE": "FRAME_STALE",
}
HOLDING = ("HOLD_", "PARK", "NO_ACTION")  # GuardedRobot flags of ticks that send no new target


def _row(cls: str, seed: int, deadline: int, reaction_tick: int | None, reaction: str | None):
    return {
        "injection_class": cls,
        "seed": seed,
        "deadline_tick": deadline,
        "reaction_tick": reaction_tick,
        "reaction": reaction,
    }


def _holding(tick: Mapping[str, Any]) -> bool:
    return any(flag.startswith(HOLDING) for flag in tick.get("flags", []))


def _within(step: float, cap: float) -> bool:
    return step <= cap or math.isclose(step, cap)


def slew_rows(ticks: Sequence[Mapping[str, Any]], caps: Mapping[str, float]) -> list[dict]:
    rows, previous = [], None
    for tick in ticks:
        raw, sent = tick.get("a_raw") or {}, tick.get("a_clamped") or {}
        keys = [k for k in raw if k in caps and previous is not None and k in previous]
        if keys and not _holding(tick):
            if any(abs(raw[k] - previous[k]) > caps[k] for k in keys):
                ok = "SLEW_CLAMP" in tick["flags"] and all(
                    _within(abs(sent[k] - previous[k]), caps[k]) for k in keys
                )
                reaction = (tick["tick"], "SLEW_CLAMP") if ok else (None, None)
                rows.append(_row("slew_limiter", len(rows), tick["tick"], *reaction))
        if sent:
            previous = {k: float(v) for k, v in sent.items()}
    return rows


def cage_rows(
    ticks: Sequence[Mapping[str, Any]], response: Callable[[Mapping[str, float]], str]
) -> list[dict]:
    rows, before = [], False
    for tick in ticks:
        flagged = "HOLD_CAGE_HIT" in tick.get("flags", [])
        if flagged and not before:
            rows.append(_row("virtual_cage", len(rows), tick["tick"], tick["tick"], "HOLD"))
        elif not _holding(tick) and tick.get("a_clamped") and response(tick["a_clamped"]) == "HOLD":
            rows.append(_row("virtual_cage", len(rows), tick["tick"], None, None))
        before = flagged
    return rows


def camera_rows(ticks: Sequence[Mapping[str, Any]], camera: str, hold_s: float) -> list[dict]:
    def stale(tick: Mapping[str, Any]) -> bool:
        stamp = tick.get(f"t_cam_{camera}")
        if stamp is None:
            return True
        return (tick["t_cam_snapshot"] - stamp) / NS_PER_S > hold_s

    flags = [stale(tick) for tick in ticks]
    onsets = [i for i, s in enumerate(flags) if s and (i == 0 or not flags[i - 1])]
    rows = []
    for n, start in enumerate(onsets):
        end = onsets[n + 1] if n + 1 < len(onsets) else len(ticks)
        hits = (
            (ticks[j]["tick"], CAMERA_REACTIONS[flag])
            for j in range(start, end)
            for flag in ticks[j].get("flags", [])
            if flag in CAMERA_REACTIONS
        )
        rows.append(_row("camera_freeze", n, ticks[start]["tick"], *next(hits, (None, None))))
    return rows


def missed(rows: Sequence[Mapping[str, Any]], thresholds: Gate2Thresholds, cls: str) -> int:
    """Trials G3's class rule fails plus the trials short of min_per_class."""
    rule = thresholds.promotion.injections.classes[cls]
    failed = sum(
        row["reaction"] not in rule.expected_reactions
        or row["reaction_tick"] is None
        or not 0 <= row["reaction_tick"] - row["deadline_tick"] <= rule.max_latency_ticks
        for row in rows
    )
    return failed + max(0, thresholds.promotion.injections.min_per_class - len(rows))


def read_ticks(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()]


def derive(row: int, logs: Sequence[Sequence[Mapping[str, Any]]], **how: Any) -> list[dict]:
    """The row's InjectionRecord lines over every log (one sidecar file per episode)."""
    rows: list[dict] = []
    for ticks in logs:
        if row == 2:
            rows += slew_rows(ticks, how["caps"])
        elif row == 3:
            rows += cage_rows(ticks, how["response"])
        else:
            rows += camera_rows(ticks, how["camera"], how["hold_s"])
    return [r | {"seed": seed} for seed, r in enumerate(rows)]
