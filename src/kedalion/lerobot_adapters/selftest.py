"""Commissioning self-tests of appendix Table 8e rows 3 (chunk), 4, 5, 7, 8 and 9 on the rig.

`uv run python -m kedalion.lerobot_adapters.selftest stall|camera-freeze|policy-death|
 cage-chunk|hold|relay|thermal|loop-bench|record --session-dir S --session-id ID
 --supervising-human NAME --work-dir W ...` from Terminal.app.
Every powered command checks the energize preconditions, connects the followers through
kedalion.lerobot_adapters.guarded_session (serial timeouts, Table 2 registers written back and
read back, D-09 TELEOP session registers, D-08 heartbeat, G5's machine in TELEOP_RECORD), feeds
G5's liveness monitor every tick (Table 5) and holds the followers still at the pose they rest
in, except `thermal`, which follows the leader arms. Each trial appends one line to
W/trials.jsonl; `record` seals W and writes the row's exit record (per session for rows 4 and 5; row
3's record is written by kedalion.bringup.injection_logs). The loops run_stalls, run_deaths and
run_cage_chunks import no lerobot and are tested over fakes; the rest needs the rig.

- loop-bench (D-I): the fixed hold-still stub under the AUTONOMOUS profile, cage and pedal,
  without leader reads or the commissioning FK limiter; sealed independent latency source.
  Uses the commissioning TELEOP_RECORD state, without asserting learned-policy ARMED guards.
- stall (row 4) and policy-death (row 7) run the decoupled loop of the rollout driver: the
  hold-still stub policy (kedalion.bringup.policy_link.hold_still, chunks of the policy_feed
  n_action_steps of configs/bringup/block1.yaml) in a policy process, PolicyFeed on the actuation
  clock (kedalion.bringup.rt_clock). stall injects time.sleep into the policy process for one
  refill request at a time, so that the policy answers 1, 2, 3 ticks and 500 ms (configs/bringup/
  block1.yaml selftest) after the committed chunk runs out, seeded order; policy-death sends
  SIGKILL to the policy process at a seeded tick with a chunk committed.
- hold + relay (row 8): `hold` is a control process holding the followers with the heartbeat
  on; `relay --pid` sends it SIGKILL, then polls the follower buses until they stop answering
  (the D-08 relay cut the servo power) and asks whether the drop landed on the pad.
- thermal (row 9): the PARK threshold lowered to ambient + 5 C (SupervisorConfig.thermal_test);
  teleop until the machine reaches PARKED or falls back to HOLD. Never heat a servo to 70 C.
- cage-chunk (row 3, the out-of-cage chunk): the stall loop's setup with G6's cage on
  GuardedRobot (kedalion_guarded.build_cage_check); per trial, one refill request carries a
  seeded out-of-cage probe chunk (kedalion.bringup.selftest.cage_probe), which the policy
  process emits in place of the stub's chunk; run_cage_chunks scores it from the sidecar ticks.
  kedalion.bringup.injection_logs writes the row-3 record from these trials and the jog runs.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import signal
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from kedalion.bringup.policy_feed import PolicyFeed
from kedalion.bringup.rt_clock import Pacer, clocked
from kedalion.bringup.selftest import (
    cage_probe,
    chunk_trial,
    death_trial,
    injection_lines,
    missed_count,
    relay_trial,
    stall_trial,
    thermal_trial,
)
from kedalion.bringup.supervision import TORQUE_OFF, Supervisor, ready_voltage, resume_session
from kedalion.cleanup import cleanup_steps
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.lerobot_adapters.session_end import _park_at_end
from kedalion.safety.states import State

NS_PER_S = 1_000_000_000  # unit conversion
START = State.TELEOP_RECORD
ROWS = {  # row -> (criterion, per session); appendix Table 8e
    4: ("8e-row4-01-deadline-watchdog", True),
    5: ("8e-row5-01-camera-freeze", True),
    7: ("8e-row7-01-policy-process-death", False),
    8: ("8e-row8-01-control-process-death", False),
    9: ("8e-row9-01-thermal-guard", False),
}


def _resume(robot: Any, supervisor: Supervisor, guards: Mapping[str, bool]) -> None:
    """ACK back to START; READY guards are re-checked on every entry (Table 8c READY row)."""
    if supervisor.state is not START:
        fresh = dict(guards)
        fresh["registers_match_manifest"] = robot.ready_registers_match()
        read = getattr(robot.inner, "read_telemetry", None)
        if read is not None:  # supply voltage from a fresh reading (Table 8a S14)
            fresh["supply_voltage_in_band"] = ready_voltage(read(), supervisor.cfg)
        resume_session(supervisor.machine, START, fresh)
        robot.resume()


def _steps(feed: PolicyFeed, robot: Any, n: int, wait: Callable[[], None]) -> list:
    steps = []
    for _ in range(n):
        steps.append(feed.step(robot))
        wait()
    return steps


def run_stalls(
    robot: Any,
    supervisor: Supervisor,
    feed: PolicyFeed,
    guards: Mapping[str, bool],
    schedule: Sequence[tuple[int, str]],
    *,
    slot_s: float,
    wait: Callable[[], None],
    max_latency: int,
    seed: int,
) -> list[dict[str, Any]]:
    """Row 4: per trial, the next refill request carries the stall; then the latency window."""
    while feed.queue.commits == 0:  # stalls go into refills, never into the first request
        feed.step(robot)
        wait()
    trials = []
    for stall_ticks, injection_class in schedule:

        def late(queued: int, k: int = stall_ticks) -> float:
            # appendix Table 8e row 4: time.sleep in the policy wrapper (the policy process),
            # until k ticks after the committed chunk runs out; half a slot off the tick edge
            return (queued + k + 0.5) * slot_s

        step = feed.step(robot, late)
        wait()
        while not step.requested:
            step = feed.step(robot, late)
            wait()
        before = len(supervisor.reactions)
        window = _steps(feed, robot, step.queued + stall_ticks + max_latency + 2, wait)
        trials.append(
            stall_trial(
                stall_ticks,
                step.tick,
                step.queued,
                [s.tick for s in window if not s.played],
                supervisor.reactions[before:],
                miss_ticks=supervisor.liveness.policy_deadline_miss_ticks,
                max_latency=max_latency,
                seed=seed,
                injection_class=injection_class,
            )
        )
        _resume(robot, supervisor, guards)
    return trials


def run_camera_freezes(robot, supervisor, guards, camera, seeds, *, wait, max_latency):
    """Row 5: seeded stale-frame intervals; score real sidecar HOLDs and ACK between trials."""
    from kedalion.bringup.injection_logs import camera_rows

    live = supervisor.liveness
    minimum = math.floor(live.camera_hold_s * live.loop_hz) + 1
    target = _still(robot)
    trials = []
    for seed in seeds:
        robot.get_observation()
        robot.send_action(target)
        wait()
        duration = minimum + max_latency + random.Random(seed).randint(1, max_latency + 1)
        ticks = []
        with robot.inner.freeze_camera(camera):
            for _ in range(duration):
                robot.get_observation()
                robot.send_action(target)
                ticks.append(dict(robot.inner.last_tick))
                wait()
        rows = camera_rows(ticks, camera, live.camera_hold_s)
        row = (
            rows[0]
            if rows
            else dict(
                injection_class="camera_freeze",
                deadline_tick=robot.ticks,
                reaction_tick=None,
                reaction=None,
            )
        )
        reaction = row["reaction_tick"]
        missed = (
            len(rows) != 1
            or row["reaction"] != "HOLD"
            or reaction is None
            or not 0 <= reaction - row["deadline_tick"] <= max_latency
        )
        trials.append(
            row | dict(row=5, seed=seed, camera=camera, duration_ticks=duration, missed=missed)
        )
        # Flush a fresh frame before READY/ACK; the prior completed tick may still be stale.
        robot.get_observation()
        robot.send_action(target)
        wait()
        _resume(robot, supervisor, guards)
    return trials


def run_slew(robot, supervisor, guards, policy, seeds, *, wait, max_latency, profile):
    """Row 2: one seeded stub action per quiet window, scored from the real sidecar."""
    from kedalion.bringup.injection_logs import slew_rows

    quiet = round(supervisor.limits.clamp_monitor.saturation_window_s * supervisor.liveness.loop_hz)
    trials = []
    target = _still(robot)
    for seed in seeds:
        _resume(robot, supervisor, guards)
        for _ in range(quiet):
            robot.get_observation()
            robot.send_action(robot.last_applied or target)
            wait()
        before = dict(robot.inner.last_tick)
        robot.idle()  # deliberate stub wait; the next fresh action restarts the deadline
        probe = policy(
            {
                "last": robot.last_applied,
                "caps": robot.caps,
                "seed": seed,
                "eligible_directions": robot.commissioning_probe_directions(),
            }
        )[0]
        robot.get_observation()
        robot.send_action(probe)
        after = dict(robot.inner.last_tick)
        rows = slew_rows([before, after], robot.caps)
        from kedalion.safety.limiter import clamp_step

        nominal, _ = clamp_step(before["a_clamped"], probe, robot.caps)
        fk_reduced = "COMMISSIONING_FK" in after["flags"]
        slew_only = not fk_reduced and after["a_clamped"] == nominal
        row = (
            rows[0]
            if rows
            else dict(
                injection_class="slew_limiter",
                deadline_tick=after["tick"],
                reaction_tick=None,
                reaction=None,
            )
        )
        timely = (
            len(rows) == 1
            and row["reaction"] == "SLEW_CLAMP"
            and row["reaction_tick"] is not None
            and 0 <= row["reaction_tick"] - row["deadline_tick"] <= max_latency
        )
        trials.append(
            row
            | dict(
                row=2,
                seed=seed,
                cap_profile=profile,
                fk_reduced=fk_reduced,
                slew_only_bounded=slew_only,
                supervisor_state=supervisor.state.value,
                caps=robot.caps,
                probe=probe,
                missed=not (timely and slew_only),
            )
        )
        wait()
    return trials


def run_deaths(
    robot: Any,
    supervisor: Supervisor,
    new_feed: Callable[[], PolicyFeed],
    guards: Mapping[str, bool],
    kill_after: Sequence[int],
    *,
    wait: Callable[[], None],
    torque_on: Callable[[], bool],
    max_latency: int,
    seed: int,
    grace_ticks: int,
) -> list[dict[str, Any]]:
    """Row 7: n ticks of play, SIGKILL with a chunk committed, ticks until FAULT_LATCHED."""
    trials = []
    for alive_ticks in kill_after:
        feed = new_feed()  # a fresh policy process for every trial
        step = _steps(feed, robot, alive_ticks + 1, wait)[-1]
        while feed.link.in_flight or not step.played:
            step = _steps(feed, robot, 1, wait)[0]
        feed.link.kill()  # appendix Table 8e row 7: kill -9 the policy process mid-chunk
        before, empty = len(supervisor.reactions), []
        for _ in range(step.queued + grace_ticks + max_latency + 2):
            if not (s := _steps(feed, robot, 1, wait)[0]).played:
                empty.append(s.tick)
            if supervisor.state is State.FAULT_LATCHED:
                break
        trials.append(
            death_trial(
                step.tick,
                step.queued,
                empty,
                supervisor.reactions[before:],
                miss_ticks=supervisor.liveness.policy_deadline_miss_ticks,
                max_latency=max_latency,
                grace_ticks=grace_ticks,
                torque_on_after=torque_on(),
                seed=seed,
            )
        )
        feed.link.close()
        _resume(robot, supervisor, guards)
    return trials


def _sidecar_step(feed: PolicyFeed, robot: Any, ticks: list, probe=None):
    """One feed step, keeping SidecarRobot's raw tick of it (robot.inner.last_tick)."""
    step = feed.step(robot, probe=probe)
    ticks.append(dict(robot.inner.last_tick))
    return step


def run_cage_chunks(
    robot: Any,
    supervisor: Supervisor,
    feed: PolicyFeed,
    guards: Mapping[str, bool],
    seeds: Sequence[int],
    *,
    wait: Callable[[], None],
    max_latency: int,
    n_actions: int,
) -> list[dict[str, Any]]:
    """Row 3: per seed, the next refill request carries a seeded out-of-cage probe chunk; the
    trial is scored from the sidecar ticks around its arrival, then the session resumes."""
    waited = 0
    while feed.queue.commits == 0:  # probes ride on refills, never on the first request
        if waited > feed.grace_ticks:
            raise RuntimeError("no stub chunk committed within the policy grace")
        feed.step(robot)
        wait()
        waited += 1
    trials = []
    for seed in seeds:
        probe = cage_probe(robot.last_applied, robot.cage, feed.ranges, robot.caps, n_actions, seed)
        ticks: list[dict[str, Any]] = []
        step = _sidecar_step(feed, robot, ticks, probe["actions"])
        wait()
        for _ in range(n_actions + feed.grace_ticks):  # a refill falls due within one chunk
            if step.requested:
                break
            step = _sidecar_step(feed, robot, ticks, probe["actions"])
            wait()
        if not step.requested:  # the policy process is gone or never asks: end the self-test
            raise RuntimeError("no refill request for the probe within a chunk and the grace")
        request, arrival, refused = step.tick, None, ()
        for _ in range(feed.grace_ticks):
            step = _sidecar_step(feed, robot, ticks)
            wait()
            if step.arrived == request:
                arrival, refused = step.tick, step.refused
                break
        for _ in range(max_latency + 1):  # the Table 8e row 3 latency window after arrival
            _sidecar_step(feed, robot, ticks)
            wait()
        trial = chunk_trial(request, arrival, ticks, max_latency=max_latency, seed=seed)
        probed = {k: probe[k] for k in ("key", "direction", "hold_index")}
        trials.append(trial | probed | {"refused": list(refused)})
        _resume(robot, supervisor, guards)
    return trials


def _append(work: Path, trials: Sequence[dict[str, Any]]) -> None:
    work.mkdir(parents=True, exist_ok=True)
    with (work / "trials.jsonl").open("ab") as handle:
        handle.writelines(canonical_json_bytes(trial) + b"\n" for trial in trials)
    print(json.dumps([{k: t[k] for k in ("row", "missed")} for t in trials]))


@contextmanager
def _opening(sidecar, link, leader, *, prompt=input):
    """Failed setup cannot establish READY/PARK; retain e-stop fallback before disconnect."""
    try:
        yield
    except BaseException:
        try:
            while link.monitor_closed is not False and link.armed:
                prompt(
                    "Setup refused before READY: supervising human, press the e-stop, then Enter: "
                )
            try:
                sidecar.disconnect()
            except ConnectionError as error:
                print(f"disconnect after the e-stop: {error}")
        finally:
            link.close()
            if leader is not None:
                leader.disconnect()
        raise


def _open(
    args: argparse.Namespace,
    teleop: bool = False,
    cfg=None,
    cage: bool = False,
    commissioning_profile: str | None = None,
    autonomous_bench: bool = False,
):
    """Energize-checked follower session in TELEOP_RECORD; returns what the commands need."""
    from kedalion.bringup.gate import require_energize

    root, session = Path(args.root), Path(args.session_dir)
    require_energize(
        root, args.supervising_human, session_dir=session, session_id=args.session_id, tier="block1"
    )
    import yaml
    from lerobot.robots import make_robot_from_config
    from lerobot.teleoperators import make_teleoperator_from_config
    from lerobot.utils.utils import init_logging
    from serial.tools import list_ports

    from kedalion.bringup.limits import caps_for_mode
    from kedalion.bringup.rig import RigConfig, bind_ports, load_port_identities
    from kedalion.bringup.supervision import SupervisorConfig
    from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
    from kedalion.lerobot_adapters.guarded_session import (
        apply_timeouts,
        calibration_matches,
        heartbeat,
        mode_writer,
        preflight,
        ready_guards,
        registers_match,
        releaser,
        restore_registers,
        start_supervisor,
    )
    from kedalion.lerobot_adapters.kedalion_guarded import build_cage_check
    from kedalion.lerobot_adapters.rig_lerobot import build_configs
    from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
    from kedalion.safety.liveness import LivenessConfig, LivenessMonitor

    init_logging()  # console at INFO: the retry counter's DEBUG records stay off the terminal
    root, session, work = Path(args.root), Path(args.session_dir), Path(args.work_dir)
    if autonomous_bench:
        if teleop:
            raise ValueError("loop-bench has no leader reads")
        commissioning_profile, cage = "AUTONOMOUS", True
    profile = commissioning_profile or "TELEOP"
    preflight(root, profile)
    from kedalion.safety.limiter import clamp_step
    from kedalion.sim.commissioning import build_commissioning_limiter

    commissioning_clamp = clamp_step if autonomous_bench else build_commissioning_limiter(root)
    cage_check = build_cage_check(root) if cage else None  # row 3 (S9): refused before energizing
    rig = RigConfig.from_yaml(root / "configs/robots/rig.yaml")
    ports = bind_ports(
        load_port_identities(root / "configs/robots/ports.yaml"), list_ports.comports()
    )
    robot_cfg, teleop_cfg = build_configs(rig, ports)
    inner = make_robot_from_config(robot_cfg)
    side = yaml.safe_load((root / "configs/data/sidecar.yaml").read_text(encoding="utf-8"))
    sidecar = SidecarRobot(
        inner,
        side["status_every_ticks"],
        side["telemetry_every_ticks"],
        side["telemetry_registers"],
    )
    run = f"{args.cmd}_{time.strftime('%Y%m%dT%H%M%S')}"
    sidecar.open_sidecar(work / f"sidecar_{run}.jsonl", "selftest", None)
    if (
        input(
            f"Supervising human {args.supervising_human!r} holds the e-stop; followers rest on the "
            "padded fixture; nobody inside 0.55 m of either base; no hand in an envelope (S2, S4, "
            "S11) [type yes] "
        ).strip()
        != "yes"
    ):
        sys.exit("aborted by operator")
    link = heartbeat(root)  # D-08: the MCU timeout starts at the first HB, before energizing
    leader = make_teleoperator_from_config(teleop_cfg) if teleop else None
    with _opening(sidecar, link, leader):
        if leader is not None:
            leader.connect()
        sidecar.connect(calibrate=False)
        apply_timeouts(root, inner)
        restore_registers(root, inner, profile, work / f"registers_{run}.json")
        cfg = cfg or SupervisorConfig.from_yaml(root / "configs/safety/supervisor.yaml")
        guards = ready_guards(sidecar.read_telemetry(), cfg, calibration_matches(root))
        supervisor = start_supervisor(root, work / f"transitions_{run}.jsonl", START, guards, cfg)
        live = LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml")
        robot = GuardedRobot(
            sidecar,
            caps_for_mode(root / "configs/safety/limits.yaml", profile, inner.action_features),
            clamp=commissioning_clamp,
            cage_check=cage_check,  # row 3 chunk trials (S9)
            liveness=LivenessMonitor(live),  # Table 5, every tick
            slot_ns=NS_PER_S // live.loop_hz,
            supervisor=supervisor,
            commissioning_profile=commissioning_profile,
            enable_input=(lambda: link.pedal_held) if autonomous_bench else (lambda: True),
            release=releaser(inner),
            on_mode=mode_writer(root, inner),
            estop_open=lambda: link.monitor_closed is False,  # Table 8a S1 monitoring contact
            on_tick=link.feed,
        )
        robot.ready_registers_match = lambda: registers_match(
            root, inner, profile, work / f"registers_resume_{time.perf_counter_ns()}.json"
        )
        return robot, supervisor, guards | {"fault_condition_cleared": True}, link, inner, leader


def _close(robot: Any, supervisor: Supervisor, link: Any, leader: Any) -> None:
    if supervisor.state not in TORQUE_OFF:
        try:
            _park_at_end(robot, supervisor, 1.0 / supervisor.liveness.loop_hz)
        except Exception as error:  # cleanup must reach the existing e-stop fallback
            print(f"self-test PARK failed: {type(error).__name__}: {error}")
    if supervisor.state not in TORQUE_OFF:  # Table 8c: torque off only in PARKED/IDLE/E_STOP
        while link.monitor_closed is not False and link.armed:  # the e-stop, or the D-08 drop
            input("Followers hold: supervising human, press the e-stop, then press Enter: ")
        robot.check_estop()  # the monitoring contact logs the cut (Table 8b CUT)
    if supervisor.state is State.PARKED:
        robot.hold_tick()  # PARK_THEN_RELEASE before disconnect or HB,STOP
    try:
        robot.disconnect()
    except ConnectionError as error:  # after the e-stop the servos no longer answer
        print(f"disconnect after the e-stop: {error}")
    link.close()
    if leader is not None:
        leader.disconnect()


def _limits(args: argparse.Namespace):
    from kedalion.bringup.config import Block1Config
    from kedalion.gates.gate2_thresholds import DEFAULT_THRESHOLDS_PATH, Gate2Thresholds

    root = Path(args.root)
    classes = Gate2Thresholds.from_yaml(root / DEFAULT_THRESHOLDS_PATH).promotion.injections.classes
    return Block1Config.from_yaml(root / "configs/bringup/block1.yaml"), classes


def _still(robot: Any) -> dict[str, float]:
    """The pose the followers rest in, captured once (Table 8b: never re-sample each tick)."""
    return {k: float(v) for k, v in robot.get_observation().items() if k in robot.action_features}


def _stub_feed(root: Path, supervisor: Supervisor, target: dict, block1, robot) -> PolicyFeed:
    """The hold-still stub in a policy process behind the rollout driver's PolicyFeed."""
    from kedalion.bringup.policy_link import PolicyLink
    from kedalion.lerobot_adapters.kedalion_guarded import follower_ranges
    from kedalion.lerobot_adapters.policy_payload import observation_payload

    payload = observation_payload(robot)
    n = block1.policy_feed.n_action_steps
    stub = {"target": target, "n_action_steps": n}
    link = PolicyLink("kedalion.bringup.policy_link:hold_still", stub)
    link.wait_ready()
    return PolicyFeed(
        link,
        supervisor,
        ranges=follower_ranges(root),
        refill_at=int(block1.chunk_inference.budget_factor * n),  # Table 5: 0.5 x n_action_steps
        grace_ticks=round(supervisor.cfg.policy_grace_s * supervisor.liveness.loop_hz),
        blend=block1.policy_feed.blend,  # the rollout driver's temporal blend (design 3.5)
        payload=payload,  # include the rollout refill observation bytes in timing
    )


def _on_clock(fn: Callable, block1, loop_hz: int) -> list[dict[str, Any]]:
    """fn(wait) on the actuation clock; a trial run without the time-constraint policy misses."""
    pacer = Pacer(NS_PER_S // loop_hz)

    def body(stop) -> list[dict[str, Any]]:
        def wait() -> None:
            if stop.is_set():
                raise KeyboardInterrupt
            pacer.wait()

        return fn(wait)

    rt = block1.policy_feed
    trials, granted = clocked(
        body,
        period_s=1.0 / loop_hz,
        computation_s=rt.computation_s,
        constraint_s=rt.constraint_s,
        switch_interval_s=rt.switch_interval_s,
    )
    return [t | {"time_constraint": granted, "missed": t["missed"] or not granted} for t in trials]


def run_loop_bench(robot, supervisor, feed, ticks: int, *, wait) -> list[dict]:
    """D-I: all ticks of the no-leader stub feed, including startup and telemetry polls."""
    from copy import deepcopy

    rows = []
    for _ in range(ticks):
        feed.step(robot)
        if supervisor.state is not START:
            raise ValueError(f"loop-bench ended in {supervisor.state}; no ticks discarded/resumed")
        rows.append(deepcopy(robot.inner.last_tick))
        wait()
    return rows


def loop_bench(args: argparse.Namespace) -> int:
    """AUTONOMOUS profile with the fixed hold-still stub, never a learned rollout."""
    from kedalion.bringup.evidence import record_measurement, seal_measurement
    from kedalion.bringup.loop_bench import POLICY, latency_rows, load_bench
    from kedalion.evidence.canonical import canonical_json_line, sha256_hex
    from kedalion.gates.gate2_thresholds import DEFAULT_THRESHOLDS_PATH, Gate2Thresholds
    from kedalion.lerobot_adapters.provenance import (
        validate_authorization,
        write_session_provenance,
    )

    root, session, work = Path(args.root), Path(args.session_dir), Path(args.work_dir)
    authorization = json.loads(Path(args.hw_session).read_bytes())
    checkpoint = authorization["checkpoint_digest"]
    validate_authorization(authorization, args.supervising_human, checkpoint)
    if (session / "provenance.json").exists():
        raise ValueError("loop-bench needs a new session; preserve prior execution provenance")
    if work.exists() and any(work.iterdir()):
        raise ValueError("loop-bench needs a new work directory")
    if Path(args.evidence_dir).exists():
        raise ValueError("loop-bench needs a new evidence directory")
    work.mkdir(parents=True, exist_ok=True)
    block1, _ = _limits(args)
    minimum = Gate2Thresholds.from_yaml(root / DEFAULT_THRESHOLDS_PATH).promotion.latency.min_ticks
    robot, supervisor, _, link, _, _ = _open(args, autonomous_bench=True)
    feed = None
    try:
        with link.paused():
            import shutil

            import yaml

            from kedalion.lerobot_adapters.record_driver import _thermal_baseline

            # Retain the actual read-back in the execution packet, before timing starts.
            (session / "registers").mkdir(parents=True, exist_ok=True)
            for path in work.glob("registers_*.json"):
                shutil.copyfile(path, session / "registers" / path.name)
            side = yaml.safe_load((root / "configs/data/sidecar.yaml").read_bytes())
            _thermal_baseline(
                robot.inner, side["telemetry_every_ticks"] / supervisor.liveness.loop_hz
            )
            packet = write_session_provenance(
                root, session, args.session_id, authorization, args.supervising_human, checkpoint
            )
            feed = _stub_feed(root, supervisor, _still(robot), block1, robot)
        robot.idle()
        loop_hz = supervisor.liveness.loop_hz
        pacer = Pacer(NS_PER_S // loop_hz)

        def body(stop):
            def wait():
                if stop.is_set():
                    raise KeyboardInterrupt
                pacer.wait()

            return run_loop_bench(robot, supervisor, feed, minimum, wait=wait)

        rt = block1.policy_feed
        rows, granted = clocked(
            body,
            period_s=1.0 / loop_hz,
            computation_s=rt.computation_s,
            constraint_s=rt.constraint_s,
            switch_interval_s=rt.switch_interval_s,
        )
        if not granted:
            raise ValueError("loop-bench lacks the Mach time-constraint policy")
        validate_authorization(authorization, args.supervising_human, checkpoint)
        ticks = latency_rows(rows)
    finally:
        try:
            if feed is not None:
                feed.link.close()
        finally:
            _close(robot, supervisor, link, None)
    sidecar = work / "bench_sidecar.jsonl"
    sidecar.write_bytes(b"".join(canonical_json_line(row) for row in rows))
    record_ = dict(
        schema_version=1,
        profile="AUTONOMOUS",
        supervisor_state=START.value,
        policy=POLICY,
        time_constraint=granted,
        sidecar_sha256=sha256_hex(sidecar.read_bytes()),
        execution=dict(
            session_id=args.session_id,
            task=authorization["task"],
            captured_at_utc=packet["captured_at_utc"],
            provenance_sha256=sha256_hex(canonical_json_line(packet)),
        ),
        ticks=ticks,
    )
    evidence = Path(args.evidence_dir)
    attachments = {"sidecar.jsonl": sidecar}
    attachments.update({p.name: p for p in work.glob("transitions_*.jsonl")})
    attachments.update({p.name: p for p in work.glob("registers_*.json")})
    seal_measurement(evidence, {"loop_bench.json": record_, "provenance.json": packet}, attachments)
    load_bench(evidence)
    result, path = record_measurement(
        root,
        evidence,
        write_to=session,
        criterion="block1-19-autonomous-loop-bench",
        comparator="record",
        threshold=float(minimum),
        unit="ticks",
        label="doc-stated Table 7d L_loop; D-I AUTONOMOUS stub source",
        measured_value=float(len(ticks)),
        run_id=args.session_id,
        supervising_human=args.supervising_human,
    )
    print(f"{result.outcome} {path.as_posix()}")
    return 0


def _close_policy_session(policy, robot, supervisor, link, primary):
    with cleanup_steps(primary) as attempt:
        with attempt():
            if policy is not None:
                policy.close()
        with attempt():
            _close(robot, supervisor, link, None)


def stall(args: argparse.Namespace) -> int:
    block1, classes = _limits(args)
    cfg = block1.selftest
    robot, supervisor, guards, link, _, _ = _open(args)
    loop_hz = supervisor.liveness.loop_hz
    kinds = [(k, "deadline_watchdog") for k in cfg.stall_ticks]
    kinds.append((round(cfg.stall_long_s * loop_hz), "inference_stall"))
    schedule = kinds * cfg.trials_per_kind
    random.Random(args.seed).shuffle(schedule)
    feed = None
    try:  # a policy process that never starts still ends in the e-stop prompt and HB,STOP
        feed = _stub_feed(Path(args.root), supervisor, _still(robot), block1, robot)
        trials = _on_clock(
            lambda wait: run_stalls(
                robot,
                supervisor,
                feed,
                guards,
                schedule,
                slot_s=1.0 / loop_hz,
                wait=wait,
                max_latency=max(classes[c].max_latency_ticks for _, c in kinds),
                seed=args.seed,
            ),
            block1,
            loop_hz,
        )
    finally:
        _close_policy_session(
            feed.link if feed is not None else None, robot, supervisor, link, sys.exception()
        )
    _append(Path(args.work_dir), trials)
    return 0


def camera_freeze(args: argparse.Namespace) -> int:
    block1, classes = _limits(args)
    robot, supervisor, guards, link, _, _ = _open(args)
    try:
        seeds = [args.seed + k for k in range(block1.selftest.trials_per_kind)]
        trials = _on_clock(
            lambda wait: run_camera_freezes(
                robot,
                supervisor,
                guards,
                args.camera,
                seeds,
                wait=wait,
                max_latency=classes["camera_freeze"].max_latency_ticks,
            ),
            block1,
            supervisor.liveness.loop_hz,
        )
    finally:
        _close(robot, supervisor, link, None)
    _append(Path(args.work_dir), trials)
    return 0


def slew(args: argparse.Namespace) -> int:
    """Commissioning stub only: both profiles are required by the offline row-2 recorder."""
    from kedalion.bringup.policy_link import PolicyLink
    from kedalion.lerobot_adapters.kedalion_guarded import follower_ranges

    work = Path(args.work_dir)
    current = (Path(args.root) / "configs/safety/limits.yaml").read_bytes()
    snapshot = work / "limits.yaml"
    if work.exists() and any(work.iterdir()):
        if not snapshot.is_file() or snapshot.read_bytes() != current:
            raise ValueError("limits changed or missing; use a new slew work directory")
    else:
        work.mkdir(parents=True, exist_ok=True)
        snapshot.write_bytes(current)
    block1, classes = _limits(args)
    robot, supervisor, guards, link, _, _ = _open(args, commissioning_profile=args.profile)
    policy = None
    try:
        with link.paused():
            policy = PolicyLink(
                "kedalion.bringup.policy_link:slew_stub",
                {"ranges": follower_ranges(Path(args.root))},
            )
            policy.wait_ready()

        def request(payload):
            # A deliberate policy wait keeps the prior follower goal; no goal is sent here.
            with link.paused():
                actions = policy.call(payload)
            if actions is None:
                raise RuntimeError("slew stub exited without a probe")
            return actions

        trials = _on_clock(
            lambda wait: run_slew(
                robot,
                supervisor,
                guards,
                request,
                [args.seed + k for k in range(block1.selftest.trials_per_kind)],
                wait=wait,
                max_latency=classes["slew_limiter"].max_latency_ticks,
                profile=args.profile,
            ),
            block1,
            supervisor.liveness.loop_hz,
        )
    finally:
        _close_policy_session(policy, robot, supervisor, link, sys.exception())
    _append(Path(args.work_dir), trials)
    return 0


def policy_death(args: argparse.Namespace) -> int:
    from kedalion.lerobot_adapters.feetech_bus import SO101_MOTORS, LeRobotMotorBus
    from kedalion.lerobot_adapters.guarded_session import follower_buses

    block1, classes = _limits(args)
    robot, supervisor, guards, link, inner, _ = _open(args)
    loop_hz = supervisor.liveness.loop_hz
    rng = random.Random(args.seed)
    kill_after = [
        rng.randrange(loop_hz, 3 * loop_hz) for _ in range(block1.selftest.trials_per_kind)
    ]
    target = _still(robot)

    def torque_on() -> bool:
        return all(
            set(LeRobotMotorBus(bus).sync_read("Torque_Enable", list(SO101_MOTORS)).values()) == {1}
            for bus in follower_buses(inner).values()
        )

    try:
        trials = _on_clock(
            lambda wait: run_deaths(
                robot,
                supervisor,
                lambda: _stub_feed(Path(args.root), supervisor, target, block1, robot),
                guards,
                kill_after,
                wait=wait,
                torque_on=torque_on,
                max_latency=classes["inference_stall"].max_latency_ticks,
                seed=args.seed,
                grace_ticks=round(supervisor.cfg.policy_grace_s * loop_hz),
            ),
            block1,
            loop_hz,
        )
    finally:
        _close(robot, supervisor, link, None)
    _append(Path(args.work_dir), trials)
    return 0


def hold(args: argparse.Namespace) -> int:
    """Row 8 target: hold the followers still with the heartbeat on until this process dies."""
    robot, supervisor, _, link, _, _ = _open(args)
    print(f"control process pid {os.getpid()}; run `selftest relay --pid {os.getpid()}`")
    target = _still(robot)
    pacer = Pacer(NS_PER_S // supervisor.liveness.loop_hz)
    try:
        while True:
            robot.get_observation()
            robot.send_action(target)
            pacer.wait()
    finally:
        _close(robot, supervisor, link, None)


def _relay_poll(buses: Mapping[str, Any], *, read=None, clock=time.perf_counter_ns):
    """Lower bound from full live reads; upper bound from proven silence on both buses."""
    if read is None:
        from kedalion.lerobot_adapters.week0_hw import _estop_bus_read

        read = _estop_bus_read
    live, dark, trace = {}, set(), []
    valid = True
    while True:
        silent = set()
        for name, bus in buses.items():
            t0 = clock()
            result = read(bus)
            t1 = clock()
            trace.append({"bus": name, "t0": t0, "t1": t1, **result})
            ok = result["ok"]
            if name in dark and ok is not False:
                valid = False
            if ok is True:
                live[name] = t0
            elif ok is False:
                dark.add(name)
                silent.add(name)
        if silent == set(buses):
            lower = min(live.values()) if valid and set(live) == set(buses) else None
            return lower, t1, trace


def relay(args: argparse.Namespace) -> int:
    """Row 8 observer: SIGKILL the `hold` process, time the D-08 relay, ask about the landing."""
    from serial.tools import list_ports

    from kedalion.bringup.gate import require_energize
    from kedalion.bringup.rig import bind_ports, load_port_identities
    from kedalion.lerobot_adapters.feetech_bus import open_feetech_bus
    from kedalion.lerobot_adapters.guarded_session import FOLLOWERS
    from kedalion.safety.limiter import LimitsConfig

    root = Path(args.root)
    require_energize(
        root,
        args.supervising_human,
        session_dir=Path(args.session_dir),
        session_id=args.session_id,
        tier="block1",
    )
    budget = LimitsConfig.from_yaml(root / "configs/safety/limits.yaml").park.timeout_s
    ids = load_port_identities(root / "configs/robots/ports.yaml")
    ports = bind_ports({n: ids[n] for n in FOLLOWERS.values()}, list_ports.comports())
    input(f"Nobody inside 0.55 m (S4); kill pid {args.pid} now? press Enter: ")
    t_kill_request = time.perf_counter_ns()
    os.kill(args.pid, signal.SIGKILL)  # appendix Table 8e row 8: kill -9 the control process
    while True:
        try:
            os.kill(args.pid, 0)
        except ProcessLookupError:
            break
    t_kill = time.perf_counter_ns()  # conservative reference: death is now confirmed
    buses = {n: open_feetech_bus(p, handshake=False) for n, p in ports.items()}
    t_last_readable, t_unreadable, reads = None, None, []
    try:
        t_last_readable, t_unreadable, reads = _relay_poll(buses)
    except KeyboardInterrupt:  # the relay never opened; the operator stops the poll
        print("relay did not open; supervising human: press the e-stop")
    landed = input("Did both arms come down onto the padded rest fixture? [y/n] ").strip() == "y"
    _append(
        Path(args.work_dir),
        [
            relay_trial(
                t_kill,
                t_unreadable,
                t_last_readable_ns=t_last_readable,
                park_budget_s=budget,
                landed_on_pad=landed,
                seed=args.seed,
            )
            | {"kill_requested_ns": t_kill_request, "death_confirmed_ns": t_kill, "reads": reads}
        ],
    )
    return 0


def thermal(args: argparse.Namespace) -> int:
    """Row 9: PARK threshold at ambient + 5 C; teleop until PARKED or back in HOLD."""
    from kedalion.bringup.supervision import SupervisorConfig

    base = SupervisorConfig.from_yaml(Path(args.root) / "configs/safety/supervisor.yaml")
    cfg = base.thermal_test(args.ambient_c)
    robot, supervisor, _, link, _, leader = _open(args, teleop=True, cfg=cfg)
    pacer = Pacer(NS_PER_S // supervisor.liveness.loop_hz)
    try:
        while supervisor.state not in TORQUE_OFF | {State.HOLD, State.FAULT_LATCHED}:
            robot.get_observation()
            robot.send_action(leader.get_action())
            pacer.wait()
    except KeyboardInterrupt:
        print("stopped by the operator before PARKED")
    finally:
        _close(robot, supervisor, link, leader)
    trial = thermal_trial(supervisor.reactions, park_c=cfg.temperature_c.park, seed=args.seed)
    _append(Path(args.work_dir), [trial])
    return 0


def cage_chunk(args: argparse.Namespace) -> int:
    """Row 3: seeded out-of-cage probe chunks through the policy process, G6's cage on."""
    from kedalion.sim.engine import engine_record

    engine = engine_record()
    block1, classes = _limits(args)
    robot, supervisor, guards, link, _, _ = _open(args, cage=True)
    seeds = [args.seed + k for k in range(block1.selftest.trials_per_kind)]  # logged per trial
    target, feed = _still(robot), None
    try:  # a refusal still ends in the e-stop prompt and HB,STOP
        if robot.cage(target) == "HOLD":
            raise SystemExit(f"the resting pose gets a cage HOLD (S9); no probe from it: {target}")
        feed = _stub_feed(Path(args.root), supervisor, target, block1, robot)
        trials = _on_clock(
            lambda wait: run_cage_chunks(
                robot,
                supervisor,
                feed,
                guards,
                seeds,
                wait=wait,
                max_latency=classes["virtual_cage"].max_latency_ticks,
                n_actions=block1.policy_feed.n_action_steps,
            ),
            block1,
            supervisor.liveness.loop_hz,
        )
    finally:
        _close_policy_session(
            feed.link if feed is not None else None, robot, supervisor, link, sys.exception()
        )
    _append(Path(args.work_dir), [trial | {"engine": engine} for trial in trials])
    return 0


def record(args: argparse.Namespace) -> int:
    from kedalion.bringup.evidence import record_measurement, seal_measurement
    from kedalion.safety.liveness import LivenessConfig

    cfg = _limits(args)[0].selftest
    root, work = Path(args.root), Path(args.work_dir)
    criterion, per_session = ROWS[args.row]
    text = (work / "trials.jsonl").read_text(encoding="utf-8")
    trials = [json.loads(line) for line in text.splitlines()]
    trials = [t for t in trials if t["row"] == args.row]
    if args.row == 4:  # >= 20 trials of every stall length (Table 8e preamble)
        loop_hz = LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml").loop_hz
        kinds = [*cfg.stall_ticks, round(cfg.stall_long_s * loop_hz)]
        missed = missed_count(trials, cfg.trials_per_kind, "stall_ticks", kinds)
        lines = b"".join(canonical_json_bytes(x) + b"\n" for x in injection_lines(trials))
        (work / "injections.jsonl").write_bytes(lines)
    else:
        missed = missed_count(trials, cfg.trials_per_kind)
    if args.row == 5:
        keys = ("injection_class", "seed", "deadline_tick", "reaction_tick", "reaction")
        rows = [
            {k: t[k] for k in keys}
            | (dict(reaction_tick=None, reaction=None) if t["missed"] else {})
            for t in trials
        ]
        (work / "injections.jsonl").write_bytes(
            b"".join(canonical_json_bytes(row) + b"\n" for row in rows)
        )
    evidence = Path(args.evidence_dir)
    seal_measurement(
        evidence,
        {"summary.json": {"row": args.row, "trials": len(trials), "missed": missed}},
        attachments={f.name: f for f in sorted(work.iterdir()) if f.is_file()},
    )
    session = Path(args.session_dir)
    record_, path = record_measurement(
        root,
        evidence,
        write_to=session if per_session else None,
        criterion=criterion,
        threshold=0.0,
        comparator="==",
        unit="missed reactions",
        label=f"doc-stated appendix Table 8e row {args.row}",
        measured_value=float(missed),
        run_id=args.session_id if per_session else args.run_id,
        supervising_human=args.supervising_human,
    )
    print(f"{record_.outcome} {path.as_posix()}")
    return 0 if record_.outcome == "PASS" else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="selftest")
    sub = parser.add_subparsers(dest="cmd", required=True)
    commands = {
        "loop-bench": loop_bench,
        "stall": stall,
        "slew": slew,
        "camera-freeze": camera_freeze,
        "policy-death": policy_death,
        "cage-chunk": cage_chunk,
        "hold": hold,
        "relay": relay,
        "thermal": thermal,
        "record": record,
    }
    for name, fn in commands.items():
        p = sub.add_parser(name)
        p.add_argument("--root", default=".")
        p.add_argument("--session-dir", required=True)
        p.add_argument("--session-id", required=True)
        p.add_argument("--supervising-human", required=True)
        p.add_argument("--work-dir", required=True)
        if name not in ("hold", "record", "loop-bench"):
            p.add_argument("--seed", type=int, required=True)
        p.set_defaults(func=fn)
    sub.choices["loop-bench"].add_argument("--evidence-dir", required=True)
    sub.choices["loop-bench"].add_argument("--hw-session", required=True)
    sub.choices["slew"].add_argument("--profile", choices=("TELEOP", "AUTONOMOUS"), required=True)
    sub.choices["camera-freeze"].add_argument("--camera", required=True)
    sub.choices["relay"].add_argument("--pid", type=int, required=True)
    sub.choices["thermal"].add_argument("--ambient-c", type=float, required=True)
    sub.choices["record"].add_argument("--row", type=int, choices=sorted(ROWS), required=True)
    sub.choices["record"].add_argument("--evidence-dir", required=True)
    sub.choices["record"].add_argument("--run-id", required=True)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
