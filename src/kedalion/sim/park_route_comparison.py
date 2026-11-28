"""Generate hypothetical bounded joint-space paths for the Stage 0 F-04 comparison."""

from __future__ import annotations

import math

from kedalion.safety.limiter import clamp_step

MODES = ("stock", "synchronous", "each_arm", "left_first", "right_first")


def route(start, destination, caps, mode, timeout):
    """Include the initial pose and suppress the command on the timeout tick."""
    if mode not in MODES or type(timeout) is not int or timeout <= 0:
        raise ValueError("unknown route or invalid timeout tick")
    # Validate all three mappings even when the starting pose already equals the goal.
    clamp_step(start, destination, caps)
    if not start or any(not key.startswith(("left_", "right_")) for key in start):
        raise ValueError("motor keys must identify the left or right arm")

    travel = {
        key: math.ceil(abs(destination[key] - value) / caps[key]) for key, value in start.items()
    }
    arms = {key: key.partition("_")[0] for key in start}
    durations = {
        arm: max((travel[k] for k in start if arms[k] == arm), default=0)
        for arm in ("left", "right")
    }
    offsets = dict.fromkeys(durations, 0)
    if mode == "synchronous":
        durations = dict.fromkeys(durations, max(durations.values()))
    elif mode in ("left_first", "right_first"):
        first = mode.partition("_")[0]
        offsets["right" if first == "left" else "left"] = durations[first]
    planned = max(offsets[arm] + duration for arm, duration in durations.items())
    goals = [dict(start)]
    for tick in range(1, timeout):
        if goals[-1] == destination:
            break
        if mode == "stock":
            next_goal, _ = clamp_step(goals[-1], destination, caps)
        else:
            next_goal = {}
            for key, initial in start.items():
                arm = arms[key]
                elapsed = tick - offsets[arm]
                if elapsed <= 0:
                    next_goal[key] = initial
                elif elapsed >= durations[arm]:
                    next_goal[key] = destination[key]
                else:
                    next_goal[key] = initial + (destination[key] - initial) * (
                        elapsed / durations[arm]
                    )
        goals.append(next_goal)
    return {
        "goals": goals,
        "arrival_tick": len(goals) - 1 if goals[-1] == destination else None,
        "planned_arrival_tick": planned,
    }


def quarter_samples(goals):
    """Yield the original poses exactly and three linear samples between successive poses."""
    yield 0, goals[0]
    for tick, (previous, following) in enumerate(zip(goals[:-1], goals[1:], strict=True)):
        for quarter in (1, 2, 3):
            yield (
                4 * tick + quarter,
                {
                    key: initial + quarter / 4 * (following[key] - initial)
                    for key, initial in previous.items()
                },
            )
        yield 4 * (tick + 1), following


def validate_population(source, caps, config_digests):
    """Match the source population, its locked configuration and all original dispositions."""
    if source["setup"]["caps"] != caps or source["config_sha256"] != config_digests:
        raise ValueError("source mapping, limits or caps differ")
    rows = source["runs"]
    counts = source["counts"]
    if [row["draw"] for row in rows] != list(range(counts["draws"])):
        raise ValueError("draws are missing, repeated or out of order")
    names = {
        "START_HOLD": "excluded_start_hold",
        "CROSSED_HOLD": "completed_with_interior_hold",
        "CLEAR_AT_SAMPLED_GOALS": "completed_without_interior_hold",
        "TIMEOUT": "timed_out",
    }
    for row in rows:
        if row["start_response"] not in ("OK", "SLOW", "HOLD") or row["outcome"] not in names:
            raise ValueError("unknown initial response or source outcome")
        if (row["start_response"] == "HOLD") != (row["outcome"] == "START_HOLD"):
            raise ValueError("source outcome disagrees with the initial response")
    for outcome, key in names.items():
        if counts[key] != sum(row["outcome"] == outcome for row in rows):
            raise ValueError("source outcome counts differ")
    eligible = [row["draw"] for row in rows if row["start_response"] != "HOLD"]
    if len(eligible) != counts["eligible_starts"]:
        raise ValueError("source eligible population differs")
    return eligible
