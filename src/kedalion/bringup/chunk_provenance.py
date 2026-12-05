"""Slot-local policy deliveries and queue selections. No actuation or device dependencies.

The chunk archive is written after shutdown. The reader replays queue replacement and overlap
from deliveries, checks the recorded contributor list, then compares the proposal with the
separate guard sidecar. A production header binds the exact completed sidecar bytes by digest.
Historical unbound pairs establish proposal reconstruction only. Digests do not authenticate
the recorder or establish physical execution.
"""

from __future__ import annotations

import hashlib
import math
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from pydantic import BaseModel, ConfigDict, NonNegativeInt, PositiveInt, TypeAdapter

from kedalion.bringup.supervision import TORQUE_OFF
from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads
from kedalion.evidence.hold_resend import FOLLOWUP, TERMINAL, observation_rows

SlotEnd = Literal[
    "duration_elapsed", "supervisor_stopped", "stop_requested", "interrupted", "unreported"
]
Nonfinite = Literal["NaN", "Infinity", "-Infinity"]
Outcome = Literal["sent", "held", "park", "no_action", "no_write", "unobserved", "interrupted"]

_NO_WRITE_FLAGS = {"READ_FAIL", "HOLD_READ_FAIL"} | {f"TORQUE_OFF_{state}" for state in TORQUE_OFF}


class _Closed:
    __slots__ = ()
    __pydantic_config__ = ConfigDict(extra="forbid", allow_inf_nan=False)


@dataclass(frozen=True, slots=True)
class ActionSource(_Closed):
    commit_seq: PositiveInt
    source_tick: NonNegativeInt
    horizon: NonNegativeInt


@dataclass(slots=True)
class CapturedDelivery(_Closed):
    arrival_tick: NonNegativeInt
    source_tick: NonNegativeInt
    t_start_ns: NonNegativeInt
    t_end_ns: NonNegativeInt
    actions: list[dict[str, float | Nonfinite]]
    disposition: Literal["committed", "expired", "empty", "refused", "interrupted"] = "interrupted"
    refused: tuple[str, ...] = ()
    commit_seq: PositiveInt | None = None
    t_taken_ns: NonNegativeInt | None = None


@dataclass(slots=True)
class TickSelection(_Closed):
    tick: NonNegativeInt
    sources: tuple[ActionSource, ...] = ()
    issue_outcome: Outcome = "interrupted"
    failed_read_refill: bool | None = None
    terminal_writer_failed: bool = False


class _Header(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)
    kind: Literal["header"]
    schema_id: Literal["kedalion-chunk-provenance-v1"]
    episode_index: NonNegativeInt
    blend: tuple[float, float] | None
    n_deliveries: NonNegativeInt
    n_ticks: NonNegativeInt
    planned_ticks: NonNegativeInt | None
    slot_end: SlotEnd
    body_sha256: str
    sidecar_sha256: str | None = None


def issue_outcome(row: dict | None) -> Outcome:
    """Classify the observed guard write; a discarded selection can still have a raw proposal."""
    if not row or type(row.get("rollout_read", row).get("tick")) is not int:
        return "unobserved"
    flags = row.get("flags", [])
    if row.get("t_send_end") is None:
        return "no_write" if _NO_WRITE_FLAGS.intersection(flags) else "unobserved"
    if any(flag.startswith("HOLD") for flag in flags):
        return "held"
    if "PARK" in flags:
        return "park"
    if "NO_ACTION" in flags:
        return "no_action"
    return "sent"


def _coordinate(value):
    # Preserve the classification of nonfinite rejected coordinates in standards-compliant JSON.
    if isinstance(value, float) and not math.isfinite(value):
        return "NaN" if math.isnan(value) else ("Infinity" if value > 0 else "-Infinity")
    return value


def write_chunk_log(
    path: Path,
    episode_index: int,
    blend,
    deliveries,
    selections,
    slot_end: SlotEnd,
    planned_ticks: int | None,
    sidecar_path: Path | None = None,
) -> str:
    body = bytearray()
    for delivery in deliveries:
        row = asdict(delivery)
        row["actions"] = [
            {k: _coordinate(v) for k, v in action.items()} for action in delivery.actions
        ]
        body.extend(canonical_json_line({"kind": "delivery", **row}))
    for selection in selections:
        row = asdict(selection)
        if selection.failed_read_refill is None:
            del row["failed_read_refill"]
        if not selection.terminal_writer_failed:
            del row["terminal_writer_failed"]
        body.extend(canonical_json_line({"kind": "tick", **row}))
    header = {
        "kind": "header",
        "schema_id": "kedalion-chunk-provenance-v1",
        "episode_index": episode_index,
        "blend": blend,
        "n_deliveries": len(deliveries),
        "n_ticks": len(selections),
        "planned_ticks": planned_ticks,
        "slot_end": slot_end,
        "body_sha256": sha256_hex(body),
    }
    if sidecar_path is not None:
        with sidecar_path.open("rb") as stream:
            header["sidecar_sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".chunks-", dir=path.parent) as stage:
        staged = Path(stage) / "slot.jsonl"
        with staged.open("xb") as stream:
            header_bytes = canonical_json_line(header)
            stream.write(header_bytes)
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        path.hardlink_to(staged)  # expose complete bytes only; never replace earlier evidence
    digest = hashlib.sha256(header_bytes)
    digest.update(body)
    return digest.hexdigest()


def _read_rows(lines, kind, cls):
    schema = TypeAdapter(cls)
    names = {f.name for f in fields(cls)}
    for line in lines:
        row = strict_json_loads(line)
        # Older v1 writers retained the worker clock and the sidecar write boundary only.
        if cls is CapturedDelivery and isinstance(row, dict):
            row.setdefault("t_taken_ns", None)
        if cls is TickSelection and isinstance(row, dict):
            row.setdefault("failed_read_refill", None)
            row.setdefault("terminal_writer_failed", False)
        if not isinstance(row, dict) or row.pop("kind", None) != kind or row.keys() != names:
            raise ValueError(f"malformed {kind} record")
        yield schema.validate_json(canonical_json_line(row), strict=True)


def _load(data):
    lines = data.splitlines(keepends=True)
    if not lines:
        raise ValueError("missing chunk header")
    strict_json_loads(lines[0])
    header = _Header.model_validate_json(lines[0])
    body = lines[1:]
    if sha256_hex(b"".join(body)) != header.body_sha256:
        raise ValueError("chunk archive digest mismatch")
    if header.n_ticks == 0 or len(body) != header.n_ticks + header.n_deliveries:
        raise ValueError("empty or incomplete slot coverage")
    if header.slot_end != "unreported" and (
        header.planned_ticks is None
        or header.n_ticks > header.planned_ticks
        or (header.slot_end == "duration_elapsed" and header.n_ticks != header.planned_ticks)
    ):
        raise ValueError("recorded ticks disagree with planned duration")
    if header.blend is not None and (
        min(header.blend) < 0 or not math.isclose(sum(header.blend), 1)
    ):
        raise ValueError("invalid blend weights")
    deliveries = list(_read_rows(body[: header.n_deliveries], "delivery", CapturedDelivery))
    selections = list(_read_rows(body[header.n_deliveries :], "tick", TickSelection))
    return header, deliveries, selections


def _check_delivery(d, next_commit, n_ticks):
    if not (d.source_tick <= d.arrival_tick < n_ticks and d.t_start_ns <= d.t_end_ns):
        raise ValueError("invalid delivery timing")
    ahead = d.actions[d.arrival_tick - d.source_tick :]
    if not d.actions:
        expected = "empty"
    elif not ahead:
        expected = "expired"
    elif d.refused:
        expected = "refused"
    else:
        expected = "committed"
    if d.disposition != expected or bool(d.refused) != (expected == "refused"):
        raise ValueError("inconsistent screening disposition")
    if d.commit_seq != (next_commit if expected == "committed" else None):
        raise ValueError("invalid queue commit sequence")
    if expected == "committed":
        keys = set(ahead[0])
        if not keys or any(
            a.keys() != keys or any(not isinstance(v, float) for v in a.values()) for a in ahead
        ):
            raise ValueError("invalid committed coordinates")


def _check_delivery_clock(delivery, rows):
    source_end = rows[delivery.source_tick].get("t_bus_read_end")
    arrival = delivery.arrival_tick
    row = rows[arrival]
    # The feed takes a reply after this observation and before the issue/suppression decision.
    # Older v1 captures lack the receipt stamp. A following observation can conservatively
    # bound their no-write period when no send-start was recorded.
    upper = row.get("t_send_start")
    if TERMINAL in row:
        upper = row[TERMINAL]["t_terminal_ns"]
    if upper is None and arrival + 1 < len(rows):
        upper = rows[arrival + 1].get("t_bus_read_start")
    receipt = delivery.t_taken_ns
    if receipt is not None:
        arrival_read_end = row.get("t_bus_read_end")
        if (
            type(arrival_read_end) is not int
            or not 0 <= arrival_read_end <= receipt
            or (upper is not None and (type(upper) is not int or receipt > upper))
        ):
            raise ValueError("delivery receipt timestamp conflicts with the arrival observation")
        upper = receipt
    if (
        type(source_end) is not int
        or type(upper) is not int
        or not 0 <= source_end <= delivery.t_start_ns <= delivery.t_end_ns <= upper
    ):
        raise ValueError("delivery timing is outside the observed request and arrival")


def _replay_tick(tick, commits, blend):
    # From the latest commit, walk backwards only while its predecessor still covers this tick.
    # A short replacement can cut off an older, longer chunk even after the short chunk expires.
    newest_first = []
    for d in reversed(commits):
        h = tick - d.source_tick
        if not 0 <= h < len(d.actions):
            break
        newest_first.append((ActionSource(d.commit_seq, d.source_tick, h), d.actions[h]))
        if blend is None:
            break
    sources, raw = [], {}
    for source, action in reversed(newest_first):
        sources.append(source)
        if raw and action.keys() != raw.keys():
            raise ValueError("incompatible blend contributors")
        raw = (
            {k: blend[0] * raw[k] + blend[1] * v for k, v in action.items()}
            if raw
            else dict(action)
        )
    return tuple(sources), raw


def _check_issued_target(row, outcome, raw, previous):
    applied = row.get("a_clamped")
    observed = row.get("q_follower")
    reference = previous if previous is not None else observed
    if (
        not isinstance(reference, dict)
        or not reference
        or any(type(v) not in (int, float) for v in reference.values())
        or not isinstance(applied, dict)
        or applied.keys() != reference.keys()
        or (raw and applied.keys() != raw.keys())
        or any(type(v) not in (int, float) for v in applied.values())
    ):
        raise ValueError("incomplete issued target")
    if row.get("clamped") != sorted(k for k, v in raw.items() if applied[k] != v):
        raise ValueError("clamp attribution differs from the issued target")
    if outcome not in ("held", "no_action"):
        return
    for key, value in applied.items():
        if value == reference[key]:
            continue
        # Class C may open one or both jaws away from the closing target before latching HOLD.
        # The calibrated opening distance lives outside these two rollout records.
        if (
            "PINCH_RELEASE" in row["flags"]
            and key in ("left_gripper.pos", "right_gripper.pos")
            and isinstance(observed, dict)
            and type(observed.get(key)) in (int, float)
            and 0 <= value <= 100
            and (reference[key] < observed[key] <= value or value <= observed[key] < reference[key])
        ):
            continue
        raise ValueError("held or no-action write differs from the latched target")


def _check_guard(row, selection, sources, arrived, raw, previous):
    tick = selection.tick
    flags = row.get("flags")
    if not isinstance(flags, list) or not all(isinstance(f, str) for f in flags):
        raise ValueError("missing guard flags")
    outcome = issue_outcome(row)
    if selection.issue_outcome != outcome or outcome in ("interrupted", "unobserved"):
        raise ValueError(f"unverified guard outcome at tick {tick}")
    start, end = row.get("t_send_start"), row.get("t_send_end")
    if _NO_WRITE_FLAGS.intersection(flags) and outcome != "no_write":
        raise ValueError("suppressed guard operation records a write")
    if outcome == "no_write":
        if (
            row.get("a_clamped") != {}
            or start is not None
            or end is not None
            or "t_send_start" not in row
            or "t_send_end" not in row
        ):
            raise ValueError("suppressed tick records a write or omits its status")
    elif type(start) is not int or type(end) is not int or not 0 <= start <= end:
        raise ValueError("invalid guard write timestamps")
    if outcome != "no_write":
        _check_issued_target(row, outcome, raw, previous)
    if (outcome == "sent" and not sources) or (outcome == "no_action" and sources):
        raise ValueError("guard write disagrees with queue selection")

    # An observation failure can flush the sidecar before the feed has had a chance to mark it.
    if flags == ["READ_FAIL"] and "chunk_arrived" not in row and "policy_chunk_seq" not in row:
        return outcome
    if row.get("chunk_arrived") is not arrived:
        raise ValueError(f"delivery mark differs at tick {tick}")
    seq = row.get("policy_chunk_seq")
    if (
        "policy_chunk_seq" not in row
        or (seq is not None and type(seq) is not int)
        or seq != (sources[-1].commit_seq if sources else None)
    ):
        raise ValueError(f"selected queue revision differs at tick {tick}")
    return outcome


def _sidecar_ticks(data, *, report_interruption=False):
    rows = [strict_json_loads(line) for line in data.splitlines()]
    if any(
        not isinstance(r, dict)
        or FOLLOWUP in r
        or TERMINAL in r
        or (("rollout_read" in r or r.get("kind") == "terminal_after_read") and "tick" in r)
        for r in rows
    ):
        raise ValueError("malformed raw rollout row")
    if all("tick" in r for r in rows):
        return rows
    if any("tick" not in r and not isinstance(r.get("rollout_read"), dict) for r in rows):
        raise ValueError("incomplete coverage: unidentified sidecar write")
    # Each timeout has two durable operations. The shared validator checks the failed read,
    # an unchanged complete latched goal, the write contents/timing, and their explicit link.
    observations = observation_rows(rows)
    extra = 0
    for ordinal, row in enumerate(observations):
        if type(row.get("tick")) is not int or row["tick"] != ordinal + extra:
            raise ValueError("unexpected raw writer tick after a timeout")
        if TERMINAL in row:
            extra += 1
        if (
            TERMINAL in row
            and not row[TERMINAL].get("release_confirmed")
            and not report_interruption
        ):
            raise ValueError("incomplete coverage: interrupted terminal release after failed read")
        companion = row.pop(FOLLOWUP, None)
        if companion is not None:
            extra += 1
            row.update(companion["rollout_read"])
            for k in ("a_raw", "a_clamped", "clamped", "t_send_start", "t_send_end", "flags"):
                row[k] = companion[k]
        row["tick"] = ordinal  # guard/feed count control periods, not physical JSONL lines
    return observations


def verify_chunk_log(path: Path, sidecar_path: Path) -> dict[int, dict[str, float]]:
    """Verify coverage of recorded ticks. The header separately identifies how the slot ended."""
    return verify_chunk_bytes(path.read_bytes(), sidecar_path.read_bytes())


def verify_chunk_bytes(chunk_bytes: bytes, sidecar_bytes: bytes) -> dict[int, dict[str, float]]:
    """Replay the exact bytes admitted by a portable archive or source reader."""
    return _verify(chunk_bytes, sidecar_bytes, report_interruption=False)[0]


def report_chunk_replay(chunk_bytes, sidecar_bytes):
    """Return strictly reconstructed ticks and a separate report-only terminal disposition."""
    return _verify(chunk_bytes, sidecar_bytes, report_interruption=True)


def _verify(chunk_bytes, sidecar_bytes, *, report_interruption):
    header, deliveries, selections = _load(chunk_bytes)
    if header.sidecar_sha256 is not None and sha256_hex(sidecar_bytes) != header.sidecar_sha256:
        raise ValueError("rollout sidecar digest differs from the chunk archive")
    sidecar = _sidecar_ticks(sidecar_bytes, report_interruption=report_interruption)
    final = selections[-1]
    writer_failed = final.terminal_writer_failed
    missing_final = (
        writer_failed and final.failed_read_refill is None and len(sidecar) + 1 == len(selections)
    )
    if any(s.terminal_writer_failed for s in selections[:-1]) or (
        writer_failed
        and not (
            report_interruption
            and header.sidecar_sha256
            and header.slot_end == "interrupted"
            and final.issue_outcome == "interrupted"
            and final.tick == len(selections) - 1
        )
    ):
        raise ValueError("invalid interrupted terminal writer evidence")
    if len(sidecar) != len(selections) and not missing_final:
        raise ValueError("incomplete sidecar tick coverage")
    arrivals, next_commit = {}, 1
    previous_tick = -1
    for d in deliveries:
        _check_delivery(d, next_commit, header.n_ticks)
        if d.arrival_tick <= previous_tick:
            raise ValueError("non-increasing delivery order")
        previous_tick = d.arrival_tick
        arrivals[d.arrival_tick] = d
        next_commit += d.commit_seq is not None
    commits, rebuilt = [], {}
    disposition = {"status": header.slot_end}
    in_flight = None
    previous_target = None
    for tick, row in enumerate(sidecar):
        selection = selections[tick]
        if (
            selection.tick != tick
            or not isinstance(row, dict)
            or type(row.get("tick")) is not int
            or row["tick"] != tick
            or row.get("phase") != "rollout"
            or type(row.get("episode_index")) is not int
            or row["episode_index"] != header.episode_index
        ):
            raise ValueError("rollout identity or tick coverage mismatch")
        arrived = arrivals.get(tick)
        if arrived:
            if in_flight != arrived.source_tick:
                raise ValueError(f"delivery lacks its earlier in-flight request at tick {tick}")
            _check_delivery_clock(arrived, sidecar)
            in_flight = None
            if arrived.commit_seq is not None:
                commits.append(arrived)
        terminal = row.get(TERMINAL)
        if terminal is not None:
            if not terminal.get("release_confirmed") and (
                tick != header.n_ticks - 1
                or header.slot_end != "interrupted"
                or selection.issue_outcome != "interrupted"
                or header.sidecar_sha256 is None
            ):
                raise ValueError("interrupted terminal evidence conflicts with archive outcome")
            ref = terminal["rollout_read"]
            if "refill_requested" not in ref:
                # The strict companion schema admits either an identity or all four feed marks.
                raise ValueError("terminal selection lacks feed marks")
            row = row | {"refill_requested": ref["refill_requested"]}
        requested = row.get("refill_requested")
        premark_failure = row.get("flags") == ["READ_FAIL"] and "refill_requested" not in row
        if not premark_failure and type(requested) is not bool:
            raise ValueError(f"missing request evidence at tick {tick}")
        if selection.failed_read_refill is not None:
            if not (
                premark_failure or terminal is not None or row.get("flags") == ["HOLD_FRAME_STALE"]
            ):
                raise ValueError("failed-read refill on an ordinary tick")
            if requested is not None and requested is not selection.failed_read_refill:
                raise ValueError("failed-read refill differs from sidecar")
            requested = selection.failed_read_refill
        if requested:
            if in_flight is not None:
                raise ValueError(f"second accepted request already in flight at tick {tick}")
            in_flight = tick
        sources, raw = _replay_tick(tick, commits, header.blend)
        if selection.sources != sources:
            raise ValueError(f"queue sources differ at tick {tick}")
        final_writer_failed = writer_failed and tick == final.tick
        if final_writer_failed and premark_failure and terminal is None:
            if (
                final.failed_read_refill is None
                or type(row.get("t_bus_read_start")) is not int
                or type(row.get("t_bus_read_end")) is not int
                or not 0 <= row["t_bus_read_start"] <= row["t_bus_read_end"]
                or row.get("clamped") != []
                or row.get("a_raw") != {}
                or row.get("a_clamped") != {}
                or not isinstance(row.get("read_error"), str)
                or not row["read_error"]
                or row.get("q_follower") is not None
                or any(k not in row or row[k] is not None for k in ("t_send_start", "t_send_end"))
            ):
                raise ValueError("terminal writer failure contradicts retained observation")
            continue
        if terminal is None and (
            final_writer_failed or "TORQUE_RELEASE_UNCONFIRMED" in row.get("flags", [])
        ):
            flags = row["flags"]
            off = [f for f in flags if f in {f"TORQUE_OFF_{state}" for state in TORQUE_OFF}]
            callback_failed = (
                row.get("release_confirmed") is False
                and "TORQUE_RELEASE_UNCONFIRMED" in flags
                and isinstance(row.get("release_error"), str)
                and bool(row["release_error"])
            )
            callback_returned = (
                final_writer_failed
                and row.get("release_confirmed") is True
                and "TORQUE_RELEASE_UNCONFIRMED" not in flags
                and row.get("release_error") is None
            )
            if not (
                report_interruption
                and header.sidecar_sha256
                and header.slot_end == "interrupted"
                and tick == final.tick
                and selection.issue_outcome == "interrupted"
                and len(off) == 1
                and (callback_failed or callback_returned)
                and "read_error" in row
                and row["read_error"] is None
                and isinstance(row.get("q_follower"), dict)
                and type(row.get("t_bus_read_start")) is int
                and type(row.get("t_bus_read_end")) is int
                and 0 <= row["t_bus_read_start"] <= row["t_bus_read_end"]
                and row.get("a_raw") == {}
                and row.get("clamped") == []
                and isinstance(row.get("selected_proposal"), dict)
                and all(type(value) in (int, float) for value in row["selected_proposal"].values())
                and row["selected_proposal"] == raw
            ):
                raise ValueError("invalid interrupted terminal release")
            _check_guard(
                row,
                TickSelection(tick, selection.sources, "no_write"),
                sources,
                arrived is not None,
                raw,
                previous_target,
            )
            if final_writer_failed:
                continue
            disposition.update(
                interrupted_tick=tick,
                terminal_state=off[0].removeprefix("TORQUE_OFF_"),
                release_error=row["release_error"],
                release_confirmed=False,
                goal_written=False,
            )
            continue
        if terminal is not None:
            if (
                terminal["selected_proposal"] != raw
                or ref["chunk_arrived"] is not (arrived is not None)
                or ref["policy_chunk_seq"] != (sources[-1].commit_seq if sources else None)
            ):
                raise ValueError("terminal proposal or feed marks disagree with replay")
            if final_writer_failed:
                if final.failed_read_refill is None:
                    raise ValueError("terminal companion lacks its failed-read selection")
                continue
            if terminal.get("release_confirmed"):
                if selection.issue_outcome != "no_write":
                    raise ValueError("confirmed release disagrees with selection outcome")
                rebuilt[tick] = {}
                continue
            state = next(
                f.removeprefix("TORQUE_OFF_")
                for f in terminal["flags"]
                if f.startswith("TORQUE_OFF_")
            )
            disposition.update(
                interrupted_tick=tick,
                terminal_state=state,
                release_error=terminal["release_error"],
                release_confirmed=False,
                goal_written=False,
            )
            continue
        if (
            _check_guard(row, selection, sources, arrived is not None, raw, previous_target)
            == "no_write"
        ):
            raw = {}
        else:
            previous_target = row["a_clamped"]
        observed = row.get("a_raw")
        if (
            not isinstance(observed, dict)
            or any(type(v) not in (int, float) for v in observed.values())
            or observed != raw
        ):
            raise ValueError(f"reconstructed a_raw differs at tick {tick}")
        rebuilt[tick] = raw
    if writer_failed:
        if missing_final:
            arrived = arrivals.get(final.tick)
            if arrived:
                if (
                    arrived.source_tick != in_flight
                    or arrived.t_taken_ns is None
                    or not (
                        sidecar[arrived.source_tick]["t_bus_read_end"]
                        <= arrived.t_start_ns
                        <= arrived.t_end_ns
                        <= arrived.t_taken_ns
                    )
                ):
                    raise ValueError("unbound delivery on missing terminal observation")
                if arrived.commit_seq is not None:
                    commits.append(arrived)
            sources, _ = _replay_tick(final.tick, commits, header.blend)
            if sources != final.sources:
                raise ValueError("terminal selection differs from queue")
        disposition.update(
            interrupted_tick=final.tick,
            terminal_writer_failed=True,
            terminal_state=None,
            release_error=None,
            release_confirmed=None,
            goal_written=None,
        )
    return rebuilt, disposition
