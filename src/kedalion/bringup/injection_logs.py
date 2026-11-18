"""Table 8e rows 2, 3, 5 and 6: injection logs derived from the session sidecar, never typed.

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
  with no reaction (Table 8e row 3). These are the jog trials; the out-of-cage chunk trials
  come from `selftest cage-chunk` (its work directory's trials.jsonl, scored from its sidecar),
  and the row needs both kinds, min_per_class of each (row3_missed).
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
 [--camera NAME] [--calibration left=P --calibration right=P] [--chunk-work-dir W]` (row 3 needs
 --chunk-work-dir, the work directory of `selftest cage-chunk`)
"""

from __future__ import annotations

import argparse
import json
import math
import tempfile
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from kedalion.bringup.checks import p999_criterion, serial_timeouts_s
from kedalion.bringup.config import Block1Config
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.limits import caps_for_mode
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.exit_criteria import exit_record_path
from kedalion.gates.gate2_thresholds import DEFAULT_THRESHOLDS_PATH, Gate2Thresholds
from kedalion.safety.liveness import LivenessConfig

NS_PER_S = 1_000_000_000  # unit conversion
LIMITS = "configs/safety/limits.yaml"
ROWS = {
    2: ("slew_limiter", "8e-row2-01-slew-limiter"),
    3: ("virtual_cage", "8e-row3-01-virtual-cage"),
    5: ("camera_freeze", "8e-row5-01-camera-freeze"),
    6: ("servo_bus_loss", "8e-row6-01-servo-bus-loss"),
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
                ok = (
                    "COMMISSIONING_FK" not in tick["flags"]
                    and "SLEW_CLAMP" in tick["flags"]
                    and all(_within(abs(sent[k] - previous[k]), caps[k]) for k in keys)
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


def row6_failed_read(t):
    return (
        t.get("read_error") is not None
        or isinstance(t.get("status_byte"), str)
        or any(isinstance(v, str) for v in (t.get("telemetry") or {}).values())
    )


def row6_reaction(ticks, transitions, t0, state):
    """Locate the first accepted transition whose timestamp is bracketed by two loop starts."""
    for event in transitions:
        if event.get("accepted") is not True or event.get("to") != state or event["t_mono_ns"] < t0:
            continue
        stamp = event["t_mono_ns"]
        for i, (before, after) in enumerate(zip(ticks, ticks[1:], strict=False)):
            if before["t_loop_start"] <= stamp < after["t_loop_start"]:
                return i, stamp
    return None, None


def bus_loss_trial(ticks, transitions, liveness, *, timeout_s, timeout_reads):
    """One session's first failed bus read; ticks are chronological across its sidecars.

    Reaction stamps must fall between two observed loop starts; an unbounded final
    interval is not evidence of a five-tick reaction. No writes, including shutdown
    writes, are permitted after the failure.
    """
    ticks = sorted(ticks, key=lambda t: t["t_loop_start"])

    deadline = next((i for i, t in enumerate(ticks) if row6_failed_read(t)), None)
    if deadline is None:
        return None
    t0 = ticks[deadline]["t_bus_read_start"]

    hold_tick, hold_ns = row6_reaction(ticks, transitions, t0, "HOLD")
    fault_tick, _ = row6_reaction(ticks, transitions, t0, "FAULT_LATCHED")
    writes = sum(
        bool(t.get("a_clamped")) or t.get("t_send_start") is not None for t in ticks[deadline:]
    )
    hold_budget = liveness.motor_absent_hold_ticks / liveness.loop_hz + timeout_reads * timeout_s
    timely_hold = hold_ns is not None and 0 <= (hold_ns - t0) / NS_PER_S <= hold_budget
    timely_fault = (
        fault_tick is not None and 0 <= fault_tick - deadline <= liveness.motor_absent_fault_ticks
    )
    failed_trial = not timely_hold or not timely_fault or writes != 0
    return _row(
        "servo_bus_loss",
        0,
        deadline,
        None if failed_trial else fault_tick,
        None if failed_trial else "FAULT_LATCHED",
    ) | {
        "hold_tick": hold_tick,
        "fault_tick": fault_tick,
        "hold_latency_s": None if hold_ns is None else (hold_ns - t0) / NS_PER_S,
        "hold_budget_s": hold_budget,
        "goal_writes_after_failure": writes,
        "missed": failed_trial,
    }


def _bus_loss_inputs(root, sidecars, transitions):
    if len(sidecars) != len(transitions):
        raise ValueError("row 6 needs one --transitions file per --sidecar, in matching order")
    folders = [p.parent.resolve() for p in sidecars]
    if len(set(folders)) != len(folders):
        raise ValueError("row 6 needs one distinct session per trial")
    live = LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml")
    buses = ("follower_left", "follower_right")
    timeout = max(serial_timeouts_s(root, live, buses).values())
    reads = Block1Config.from_yaml(
        root / "configs/bringup/block1.yaml"
    ).selftest.bus_loss_timeout_reads
    trials, files = [], {}
    for seed, (sidecar, events) in enumerate(zip(sidecars, transitions, strict=True)):
        pattern = "sidecar_*.jsonl" if sidecar.name.startswith("sidecar_") else "*.jsonl"
        siblings = sorted(sidecar.parent.glob(pattern))
        ticks = [t for p in siblings for t in read_ticks(p)]
        trial = bus_loss_trial(
            ticks, read_ticks(events), live, timeout_s=timeout, timeout_reads=reads
        )
        if trial is not None:
            trials.append(trial | {"seed": seed})
        files[f"transitions_{seed:03d}.jsonl"] = events
        files |= {f"session_{seed:03d}_{p.name}": p for p in siblings}
    files |= {f"{bus}_timing.json": exit_record_path(root, p999_criterion(bus)) for bus in buses}
    files |= {
        "liveness.yaml": root / "configs/safety/liveness.yaml",
        "block1.yaml": root / "configs/bringup/block1.yaml",
    }
    return trials, files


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


def chunk_rows(trials: Sequence[Mapping[str, Any]]) -> list[dict]:
    """G3 InjectionRecord fields of the row-3 chunk trials of `selftest cage-chunk`; a trial the
    self-test scored missed (a write, a late flag, no time-constraint policy) keeps no reaction."""
    keys = ("injection_class", "seed", "deadline_tick", "reaction_tick", "reaction")
    rows = []
    for trial in (t for t in trials if t.get("row") == 3):
        row = {k: trial[k] for k in keys}
        if trial.get("missed"):
            row |= {"reaction_tick": None, "reaction": None}
        rows.append(row)
    return rows


def slew_trial_rows(trials):
    keys = ("injection_class", "seed", "deadline_tick", "reaction_tick", "reaction")
    return [
        {k: t[k] for k in keys}
        | (
            dict(reaction_tick=None, reaction=None)
            if t.get("missed")
            or t.get("fk_reduced") is not False
            or t.get("slew_only_bounded") is not True
            else {}
        )
        for t in trials
        if t.get("row") == 2
    ]


def row2_missed(natural, synthetic, thresholds):
    return missed(natural, thresholds, "slew_limiter") + sum(
        missed(
            slew_trial_rows([t for t in synthetic if t.get("cap_profile") == profile]),
            thresholds,
            "slew_limiter",
        )
        for profile in ("TELEOP", "AUTONOMOUS")
    )


def row3_missed(
    jog: Sequence[Mapping[str, Any]], chunk: Sequence[Mapping[str, Any]], thresholds
) -> int:
    """Table 8e row 3 injects both ways (jogs and an out-of-cage chunk): each kind counts its
    failed trials and its trials short of min_per_class."""
    return missed(jog, thresholds, "virtual_cage") + missed(chunk, thresholds, "virtual_cage")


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


def record_row(
    root: Path,
    row: int,
    sidecars: Sequence[Path],
    evidence_dir: Path,
    *,
    session_dir: Path,
    session_id: str,
    supervising_human: str,
    run_id: str | None = None,
    mode: str = "TELEOP",
    camera: str | None = None,
    calibrations: Mapping[str, Path] | None = None,
    chunk_work_dir: Path | None = None,
    transitions: Sequence[Path] = (),
    slew_work_dirs: Sequence[Path] = (),
):
    """Derive the row's log, seal it with its sidecar files, write the exit record (row 5 into
    the session directory with the session id as run id, as eval_cli run reads it)."""
    root = Path(root)
    cls, criterion = ROWS[row]
    logs = [read_ticks(path) for path in sidecars]
    bus_trials, bus_files = [], {}
    if row == 6:
        bus_trials, bus_files = _bus_loss_inputs(root, sidecars, transitions)
        how = {}
    elif row == 2:
        keys = sorted({k for ticks in logs for t in ticks for k in t.get("a_clamped") or {}})
        how: dict[str, Any] = {"caps": caps_for_mode(root / LIMITS, mode, keys)}
    elif row == 3:
        from kedalion.sim.replay_setup import build_replay

        setup = build_replay(
            "bimanual",
            dict(calibrations or {}),
            sim_config=root / "configs/sim/cage.yaml",
            mapping=root / "configs/sim/joint_mapping.yaml",
        )
        how = {"response": setup.cage_response}
    else:
        liveness = LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml")
        how = {"camera": camera, "hold_s": liveness.camera_hold_s}
    keys = ("injection_class", "seed", "deadline_tick", "reaction_tick", "reaction")
    rows = (
        [{key: t[key] for key in keys} for t in bus_trials]
        if row == 6
        else derive(row, logs, **how)
    )
    thresholds = Gate2Thresholds.from_yaml(root / DEFAULT_THRESHOLDS_PATH)
    count, summary = missed(rows, thresholds, cls), {"row": row}
    files = {f"sidecar_{k:03d}.jsonl": Path(p) for k, p in enumerate(sidecars)} | bus_files
    if row == 2:
        if not slew_work_dirs:
            raise ValueError("row 2 needs --slew-work-dir for both cap profiles")
        synthetic = []
        for k, work in enumerate(slew_work_dirs):
            if (work / "limits.yaml").read_bytes() != (root / LIMITS).read_bytes():
                raise ValueError("slew cap configuration changed; repeat both profiles")
            synthetic += [t for t in read_ticks(work / "trials.jsonl") if t.get("row") == 2]
            files |= {f"slew_{k}_{f.name}": f for f in sorted(work.iterdir()) if f.is_file()}
        count = row2_missed(rows, synthetic, thresholds)
        summary |= {"natural_trials": len(rows), "synthetic_trials": len(synthetic)}
        rows += slew_trial_rows(synthetic)
        files["limits.yaml"] = root / LIMITS
    if row == 6:
        summary["bus_loss_trials"] = bus_trials
    if row == 3:  # the jog trials above and the chunk trials of `selftest cage-chunk`
        work = Path(chunk_work_dir)
        chunk = chunk_rows(read_ticks(work / "trials.jsonl"))
        count = row3_missed(rows, chunk, thresholds)
        summary |= {
            "jog_trials": len(rows),
            "chunk_trials": len(chunk),
            "jog_replay_inputs": setup.inputs,
        }
        files |= {f"chunk_{f.name}": f for f in sorted(work.iterdir()) if f.is_file()}
        rows = rows + chunk
    summary |= {"trials": len(rows), "missed": count}
    with tempfile.TemporaryDirectory() as scratch:
        log = Path(scratch) / "injections.jsonl"
        log.write_bytes(b"".join(canonical_json_bytes(r) + b"\n" for r in rows))
        seal_measurement(evidence_dir, {"summary.json": summary}, {"injections.jsonl": log} | files)
    per_session = row == 5
    return record_measurement(
        root,
        evidence_dir,
        write_to=Path(session_dir) if per_session else None,
        criterion=criterion,
        threshold=0.0,
        comparator="==",
        unit="missed reactions",
        label=f"doc-stated appendix Table 8e row {row}",
        measured_value=float(count),
        run_id=session_id if per_session else run_id,
        supervising_human=supervising_human,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="injection_logs")
    parser.add_argument("--row", type=int, choices=sorted(ROWS), required=True)
    parser.add_argument("--sidecar", action="append", required=True, type=Path)
    for flag in ("--session-dir", "--session-id", "--supervising-human", "--evidence-dir"):
        parser.add_argument(flag, required=True)
    parser.add_argument("--run-id")
    parser.add_argument("--slew-work-dir", action="append", default=[], type=Path)
    parser.add_argument("--transitions", action="append", default=[], type=Path)
    parser.add_argument("--mode", default="TELEOP", choices=("TELEOP", "AUTONOMOUS"))
    parser.add_argument("--camera")
    parser.add_argument("--calibration", action="append", default=[], metavar="UNIT=PATH")
    parser.add_argument("--chunk-work-dir", type=Path)  # row 3: `selftest cage-chunk` trials
    parser.add_argument("--root", default=".", type=Path)
    args = parser.parse_args(argv)
    calibrations = dict(pair.split("=", 1) for pair in args.calibration)
    if (args.row == 5) != bool(args.camera) or (args.row != 5) != bool(args.run_id):
        parser.error("row 5 needs --camera (run id = session id); rows 2, 3 and 6 need --run-id")
    if (args.row == 2) != bool(args.slew_work_dir):
        parser.error("row 2 needs --slew-work-dir for both profiles, only row 2")
    if (args.row == 3) != bool(args.chunk_work_dir):
        parser.error("row 3 needs --chunk-work-dir (the selftest cage-chunk trials), only row 3")
    if (args.row == 6) != bool(args.transitions):
        parser.error("row 6 needs --transitions for each sidecar, only row 6")
    try:
        record, path = record_row(
            args.root,
            args.row,
            args.sidecar,
            Path(args.evidence_dir),
            session_dir=Path(args.session_dir),
            session_id=args.session_id,
            supervising_human=args.supervising_human,
            run_id=args.run_id,
            mode=args.mode,
            camera=args.camera,
            calibrations={unit: Path(p) for unit, p in calibrations.items()},
            chunk_work_dir=args.chunk_work_dir,
            transitions=args.transitions,
            slew_work_dirs=args.slew_work_dir,
        )
    except (OSError, ValueError, KeyError) as error:
        print(f"injection_logs: {error}")
        return 2
    print(f"{record.outcome} {path.as_posix()} (missed {record.measured_value:g})")
    return 0 if record.outcome == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
