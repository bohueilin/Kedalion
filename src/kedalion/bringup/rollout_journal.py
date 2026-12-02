"""Count each control period once across failed reads and their later dispositions."""

from bisect import bisect_right
from collections import Counter

from kedalion.evidence.canonical import strict_json_loads
from kedalion.evidence.hold_resend import FOLLOWUP, TERMINAL, observation_rows
from kedalion.safety.translog import verify_transition_bytes

SOURCE = "OBSERVED_HOLD_JOURNAL_V1"
MARK = "hold_resend"
TERMINAL_MARK = "terminal_after_read"
STATUSES = {"verified", "no_transition_source", "outside_transition_coverage", "no_previous_goal"}


def journal_counts(rows):
    statuses = [row[MARK] for row in rows if MARK in row]
    terminals = [row[TERMINAL_MARK] for row in rows if TERMINAL_MARK in row]
    if (
        (
            terminals
            and (
                len(terminals) != 1
                or terminals[0] is not True
                or TERMINAL_MARK not in rows[-1]
                or MARK in rows[-1]
            )
        )
        or (not statuses and not terminals)
        or any(s not in STATUSES for s in statuses)
    ):
        raise ValueError("invalid retained rollout journal status")
    return {
        "raw_lines": len(rows) + len(statuses) + len(terminals),
        **({"terminal_release_failures": len(terminals)} if terminals else {}),
        "keyed_observations": len(rows),
        "verified_hold_resends": statuses.count("verified"),
        "unverified": dict(Counter(s for s in statuses if s != "verified")),
    }


def _states(data):
    if data is None:
        return None
    if verify_transition_bytes(data):
        raise ValueError("invalid transition chain for HOLD resend")
    rows = [strict_json_loads(line) for line in data.splitlines()]
    times = []
    states = []
    last = -1
    for e in rows:
        t = e.get("t_mono_ns")
        if type(t) is not int or t < last or t < 0 or type(e.get("accepted")) is not bool:
            raise ValueError("invalid transition timestamp for HOLD resend")
        last = t
        if e["accepted"] and e["from"] != e["to"]:
            times.append(t)
            states.append(e["to"])
    if rows and rows[0]["from"] != "IDLE":
        raise ValueError("HOLD resend needs the original connection transition chain")
    return times, states, last


def normalize(rows, transitions, *, expected_episode=None):
    if any(
        MARK in row
        or TERMINAL_MARK in row
        or TERMINAL in row
        or (row.get("kind") == "terminal_after_read" and "tick" in row)
        for row in rows
    ):
        raise ValueError("reserved HOLD resend marker in raw sidecar")
    if not any("tick" not in r for r in rows):
        return rows, None
    if not any(
        "tick" in r
        or "HOLD_FRAME_STALE" in (r.get("flags") or [])
        or ("t_send_start" in r and "a_clamped" in r and "t_loop_start" not in r)
        for r in rows
    ):
        # Old standalone timing/aggregate inputs sometimes lack tick identity on every row.
        # The slot-level reports retain their own strict phase/ordinal checks for such inputs.
        return rows, None
    observations = observation_rows([dict(row) for row in rows], allow_unknown_prior=True)
    connection = _states(transitions)
    previous_goal = None
    extra = 0
    for ordinal, row in enumerate(observations):
        raw_tick = row["tick"]
        if type(raw_tick) is not int or raw_tick != ordinal + extra:
            raise ValueError("unexpected gap in raw rollout observation or companion IDs")
        if row.get("phase") != "rollout" or type(row.get("episode_index")) is not int:
            raise ValueError("sparse journal does not identify a rollout")
        if expected_episode is None:
            expected_episode = row["episode_index"]
        if row["episode_index"] != expected_episode:
            raise ValueError("sparse journal episode differs from the launcher source")
        start = row.get("t_bus_read_start")
        read = row.get("t_bus_read_end")
        loop = row.get("t_loop_start", start)
        if any(type(t) is not int for t in (start, read, loop)) or not 0 <= loop <= start <= read:
            raise ValueError("sparse journal has missing or reversed read timestamps")
        row["tick"] = (
            ordinal  # reporting ordinal; the source retains writer tick IDs including sparse lines
        )
        terminal = row.pop(TERMINAL, None)
        if terminal is not None:
            row[TERMINAL_MARK] = True
            row["flags"] = [*row["flags"], *terminal["flags"]]
            continue
        companion = row.pop(FOLLOWUP, None)
        if companion is None:
            if row.get("t_send_end") is not None:
                previous_goal = row.get("a_clamped")
            continue
        extra += 1
        start, end = companion["t_send_start"], companion["t_send_end"]
        if connection is None:
            status = "no_transition_source"
        else:
            times, states, last = connection
            a, b = bisect_right(times, start), bisect_right(times, end)
            if not a or end > last:
                status = "outside_transition_coverage"
            elif a != b or states[a - 1] != "HOLD":
                raise ValueError("anonymous resend crosses or lies outside the recorded HOLD state")
            else:
                status = "verified" if previous_goal is not None else "no_previous_goal"
        row[MARK] = status
        if status == "verified":
            for key in ("t_send_start", "t_send_end", "a_clamped"):
                row[key] = companion[key]
            row["flags"] = [*row["flags"], *companion["flags"]]
    return observations, journal_counts(observations)
