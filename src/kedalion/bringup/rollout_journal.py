"""Count each control period once across failed reads and their later dispositions."""

from bisect import bisect_right
from collections import Counter

from kedalion.evidence.canonical import strict_json_loads
from kedalion.evidence.hold_resend import FOLLOWUP, TERMINAL, observation_rows
from kedalion.safety.translog import verify_transition_bytes

SOURCE = "OBSERVED_HOLD_JOURNAL_V1"
MARK = "hold_resend"
TERMINAL_MARK = "terminal_after_read"
STATE_EVIDENCE = "terminal_state_evidence"
STATUSES = {"verified", "no_transition_source", "outside_transition_coverage", "no_previous_goal"}


def journal_counts(rows):
    statuses = [row[MARK] for row in rows if MARK in row]
    terminals = [row[TERMINAL_MARK] for row in rows if TERMINAL_MARK in row]
    failures = [i for i, row in enumerate(rows) if row.get(TERMINAL_MARK) is True]
    if (
        (
            terminals
            and (
                len(terminals) != 1
                or any(s is not True and s != "release_confirmed" for s in terminals)
                or (failures and failures != [len(rows) - 1])
                or any(MARK in row and TERMINAL_MARK in row for row in rows)
            )
        )
        or (not statuses and not terminals and not any(STATE_EVIDENCE in row for row in rows))
        or any(s not in STATUSES for s in statuses)
    ):
        raise ValueError("invalid retained rollout journal status")
    return {
        "raw_lines": len(rows) + len(statuses) + len(terminals),
        **({"terminal_release_failures": len(failures)} if failures else {}),
        **(
            {"terminal_release_confirmations": terminals.count("release_confirmed")}
            if "release_confirmed" in terminals
            else {}
        ),
        "keyed_observations": len(rows),
        "verified_hold_resends": statuses.count("verified"),
        "unverified": dict(Counter(s for s in statuses if s != "verified")),
    }


def failed_read_release(rows, journal):
    """Summarize callback evidence independently of the policy archive."""
    counts = journal or {}
    confirmed = counts.get("terminal_release_confirmations", 0)
    failed = counts.get("terminal_release_failures", 0)
    final = rows[-1] if rows else {}
    if "READ_FAIL" not in (final.get("flags") or []):
        if not (confirmed or failed):
            return None
        outcome = "not_a_failed_read"
    elif TERMINAL_MARK in final:
        outcome = (
            "release_confirmed" if final[TERMINAL_MARK] == "release_confirmed" else "release_failed"
        )
    elif MARK in final:
        outcome = "hold_resend"
    else:
        outcome = "unobserved"
    return {
        "confirmed_callbacks": confirmed,
        "failed_callbacks": failed,
        "final_read_outcome": outcome,
    }


def _states(data, observed_through_ns):
    if data is None:
        if observed_through_ns is not None:
            raise ValueError("worker observation horizon lacks a transition source")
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
    if observed_through_ns is not None and (
        type(observed_through_ns) is not int or observed_through_ns < last or not rows
    ):
        raise ValueError("invalid worker transition observation horizon")
    return times, states, last, observed_through_ns


def terminal_state_evidence(terminal, connection):
    if connection is None:
        return "no_transition_source"
    times, states, last, horizon = connection
    stamp = terminal["t_terminal_ns"]
    position = bisect_right(times, stamp)
    if not position or (horizon is not None and stamp > horizon):
        raise ValueError("terminal release outside transition coverage")
    if f"TORQUE_OFF_{states[position - 1]}" not in terminal["flags"]:
        raise ValueError("terminal release state differs from its transition journal")
    if horizon is None and stamp > last:
        return "insufficient_transition_coverage"
    return "verified"


def _ordinary_states(rows, connection):
    for ordinal, row in enumerate(rows):
        if "t_state_sample_ns" not in row:
            continue  # Historical ordinary rows did not sample the state clock.
        flags = row.get("flags") or []
        stamp = row["t_state_sample_ns"]
        read = row.get("t_bus_read_end")
        next_read = rows[ordinal + 1].get("t_bus_read_start") if ordinal + 1 < len(rows) else None
        if (
            type(stamp) is not int
            or type(read) is not int
            or not 0 <= read <= stamp
            or (next_read is not None and (type(next_read) is not int or next_read < stamp))
            or not isinstance(flags, list)
            or not all(isinstance(flag, str) for flag in flags)
            or len([f for f in flags if f.startswith("TORQUE_OFF_")]) != 1
            or not {
                "TORQUE_OFF_IDLE",
                "TORQUE_OFF_PARKED",
                "TORQUE_OFF_E_STOP_ACTIVE",
            }.intersection(flags)
        ):
            raise ValueError("ordinary torque-off has an invalid state sample")
        row[STATE_EVIDENCE] = terminal_state_evidence(
            {"t_terminal_ns": stamp, "flags": flags}, connection
        )


def normalize(rows, transitions, *, expected_episode=None, observed_through_ns=None):
    if any(
        MARK in row
        or STATE_EVIDENCE in row
        or TERMINAL_MARK in row
        or TERMINAL in row
        or (row.get("kind") == "terminal_after_read" and "tick" in row)
        for row in rows
    ):
        raise ValueError("reserved HOLD resend marker in raw sidecar")
    if not any("tick" not in row or "t_state_sample_ns" in row for row in rows):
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
    connection = _states(transitions, observed_through_ns)
    _ordinary_states(observations, connection)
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
            extra += 1
            row[TERMINAL_MARK] = "release_confirmed" if terminal.get("release_confirmed") else True
            row[STATE_EVIDENCE] = terminal_state_evidence(terminal, connection)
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
            times, states, last, _ = connection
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
