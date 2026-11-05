"""Map one SidecarRobot raw tick onto G5's LivenessTick (appendix Table 5 inputs).

A failed observation read or Status poll marks the bus absent: lerobot's sync_read reports the
bus, not the motor (motors/motors_bus.py:1128-1171), so G5's absent-tick counters run on the key
"bus". The overrun flag compares the tick's work (loop start to the end of send_action) with
the slot. A camera without a frame has an infinite age (G5 reacts with FAULT). The policy stall
count is not in the raw tick and stays 0; the policy wrapper owns it.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from kedalion.safety.liveness import LivenessTick

NS_PER_S = 1_000_000_000  # unit conversion


def liveness_tick(raw: Mapping[str, Any], slot_ns: int | None) -> LivenessTick:
    failed = (
        raw.get("read_error") is not None
        or isinstance(raw.get("status_byte"), str)
        or any(isinstance(v, str) for v in (raw.get("telemetry") or {}).values())
    )
    start, end = raw.get("t_loop_start"), raw.get("t_send_end")
    overrun = (
        slot_ns is not None and start is not None and end is not None and end - start > slot_ns
    )
    snapshot = raw.get("t_cam_snapshot")
    ages: dict[str, float] = {}
    for key, stamp in raw.items():
        if key.startswith("t_cam_") and key != "t_cam_snapshot":
            fresh = stamp is not None and snapshot is not None
            ages[key.removeprefix("t_cam_")] = (snapshot - stamp) / NS_PER_S if fresh else math.inf
    return LivenessTick(
        motors_absent=frozenset({"bus"}) if failed else frozenset(),
        overrun=overrun,
        camera_age_s=ages,
    )
