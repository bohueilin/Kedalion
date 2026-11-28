"""Pair generated relative-motion controller scores on the original held-out twin groups."""

import math


def _group_values(score):
    g, episodes, steps = (score[k] for k in ("groups", "episodes", "steps"))
    if (
        any(type(n) is not int or n < 1 for n in (g, episodes, steps))
        or episodes != 2 * g
        or steps % episodes
    ):
        raise ValueError("invalid twin-group, episode or step denominator")
    rows = score["per_group_next_mean_mm"]
    values = {}
    for row in rows:
        group, mm = row["group"], row["mm"]
        if (
            type(group) is not int
            or group in values
            or type(mm) not in (int, float)
            or not math.isfinite(mm)
            or mm < 0
        ):
            raise ValueError("expected a finite nonnegative error per unique group")
        values[group] = mm
    if len(values) != g:
        raise ValueError("group list does not cover its stated denominator")
    return values


def matched_group_errors(reference: dict, control: dict) -> dict:
    """Describe control minus reference in mm after matching original twin-group IDs.

    Scores must be taken from the same source, grouping, seed, plant and response.
    The caller retains those identities with this numerical comparison.
    """
    a, b = _group_values(reference), _group_values(control)
    if set(a) != set(b) or reference["steps"] != control["steps"]:
        raise ValueError("both conditions must cover the same groups and number of updates")
    delta = {g: b[g] - a[g] for g in sorted(a)}
    return {
        "groups": len(delta),
        "episodes": reference["episodes"],
        "steps": reference["steps"],
        "control_minus_reference_mm": delta,
        "mean_difference_mm": math.fsum(delta.values()) / len(delta),
        "control_higher_groups": sum(v > 0 for v in delta.values()),
        "equal_groups": sum(v == 0 for v in delta.values()),
        "control_lower_groups": sum(v < 0 for v in delta.values()),
    }
