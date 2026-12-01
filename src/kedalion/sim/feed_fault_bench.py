"""Deterministic faults through the production feed, with in-memory devices and a stub policy.

This is sim-only execution evidence, not a physical session or a timing benchmark.
Run with ``python -m kedalion.sim.feed_fault_bench --out <new-directory>``.
Use ``--verify <directory>`` to reconstruct every metric from retained tick records.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import yaml

from kedalion.bringup.config import Block1Config
from kedalion.bringup.policy_feed import PolicyFeed
from kedalion.bringup.policy_link import Delivery
from kedalion.bringup.supervision import Supervisor, SupervisorConfig
from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig, LivenessMonitor, LivenessTick, Reaction
from kedalion.safety.machine import SupervisorMachine
from kedalion.safety.states import State
from kedalion.sim.fake_devices import FakeBimanual, FakeBus, FakeCamera

CONDITIONS = (
    "control",
    "camera_stopped",
    "frame_absent",
    "frozen_content",
    "policy_stall",
    "policy_death",
    "refused_chunk",
)
CAMERAS = ("wrist_left", "wrist_right", "overhead")
MOTORS = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")
KEYS = tuple(f"{arm}_{motor}.pos" for arm in ("left", "right") for motor in MOTORS)
CONFIG_PATHS = (
    "configs/safety/limits.yaml",
    "configs/safety/liveness.yaml",
    "configs/safety/supervisor.yaml",
    "configs/bringup/block1.yaml",
    "configs/data/sidecar.yaml",
)
SOURCE_PATHS = (
    "src/kedalion/sim/feed_fault_bench.py",
    "src/kedalion/sim/fake_devices.py",
    "src/kedalion/bringup/policy_feed.py",
    "src/kedalion/bringup/policy_link.py",
    "src/kedalion/bringup/chunk_provenance.py",
    "src/kedalion/bringup/config.py",
    "src/kedalion/bringup/supervision.py",
    "src/kedalion/bringup/liveness_ticks.py",
    "src/kedalion/lerobot_adapters/guarded_robot.py",
    "src/kedalion/lerobot_adapters/sidecar_robot.py",
    "src/kedalion/safety/liveness.py",
    "src/kedalion/safety/machine.py",
    "src/kedalion/safety/limiter.py",
    "src/kedalion/safety/clamp_monitor.py",
    "src/kedalion/safety/states.py",
    "src/kedalion/safety/config.py",
    "src/kedalion/evidence/canonical.py",
    "src/kedalion/evidence/hold_resend.py",
    "pyproject.toml",
    "uv.lock",
)


def _bytes(value) -> bytes:
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass
class TickClock:
    slot_ns: int
    tick: int = 0

    def __call__(self) -> int:
        return self.tick * self.slot_ns

    def advance(self) -> None:
        self.tick += 1


class MovingFollower(FakeBimanual):
    """Immediate target following, with explicit faulty camera publications."""

    def __init__(self, clock: TickClock, condition: str, onset: int, *, capture_clock=None):
        super().__init__()
        self.clock, self.condition, self.onset = clock, condition, onset
        self.capture_clock = clock if capture_clock is None else capture_clock
        self.positions = {k: 10.0 if "gripper" in k else 0.0 for k in KEYS}
        self.action_features = dict.fromkeys(KEYS, float)
        self.observation_features = dict(self.action_features)
        self.left_arm.bus, self.right_arm.bus = FakeBus(MOTORS), FakeBus(MOTORS)
        self.cameras = {name: FakeCamera() for name in CAMERAS}

    def get_observation(self):
        active = self.clock.tick >= self.onset
        obs = dict(self.positions)
        for name, camera in self.cameras.items():
            with camera.frame_lock:
                if active and self.condition == "frame_absent":
                    camera.latest_frame = camera.latest_timestamp = None
                elif not (active and self.condition == "camera_stopped"):
                    camera.latest_timestamp = self.capture_clock() / 1e9
                    if not (active and self.condition == "frozen_content"):
                        camera.latest_frame = np.full((8, 8, 3), self.clock.tick % 256, np.uint8)
                if camera.latest_frame is not None:
                    obs[name] = camera.latest_frame
        return obs

    def send_action(self, action):
        sent = super().send_action(action)
        self.positions.update(sent)
        return sent


class MovingPolicy:
    """One-tick replies whose targets identify both request tick and horizon.

    No process, inference engine or hardware is emulated beyond this explicit link surface.
    """

    def __init__(self, clock, condition, onset, n_actions):
        self.clock, self.condition, self.onset, self.n_actions = clock, condition, onset, n_actions
        self.pending = None
        self.requests = []

    @property
    def alive(self):
        return not (self.condition == "policy_death" and self.clock.tick >= self.onset)

    @property
    def in_flight(self):
        return self.pending is not None

    def request(self, tick, payload, stall_s=0.0, probe=None):
        if self.in_flight or not self.alive:
            return False
        self.pending = (tick, self.clock(), probe)
        self.requests.append(tick)
        return True

    def take(self):
        if self.pending is None or not self.alive:
            return None
        if self.condition == "policy_stall" and self.clock.tick >= self.onset:
            return None
        source, start, probe = self.pending
        if self.clock.tick <= source:
            return None
        self.pending = None
        actions = []
        for horizon in range(self.n_actions):
            action = {}
            for i, key in enumerate(KEYS):
                action[key] = (
                    10.0 + 0.01 * (source + horizon) + 0.00001 * source
                    if "gripper" in key
                    else 0.02 * (i + 1) * (source + horizon) + 0.00002 * (i + 1) * source
                )
            actions.append(action)
        if probe is not None:
            actions = [dict(a) for a in probe]
        if self.condition == "refused_chunk" and self.clock.tick >= self.onset:
            for action in actions:
                action["left_shoulder_pan.pos"] = 95.0
        return Delivery(source, actions, start, self.clock())


class ObservedLivenessMonitor(LivenessMonitor):
    """Retain the actual input without changing production monitor behavior."""

    last_input = None

    def observe(self, tick):
        self.last_input = tick
        return super().observe(tick)


@dataclass
class BenchSession:
    clock: TickClock
    follower: MovingFollower
    side: SidecarRobot
    supervisor: Supervisor
    robot: GuardedRobot
    feed: PolicyFeed
    monitor: ObservedLivenessMonitor


def make_session(
    root: Path, condition: str, onset_tick: int, *, capture_clock=None
) -> BenchSession:
    """Compose the production path without opening a device, stream, or output file."""
    if condition not in CONDITIONS or type(onset_tick) is not int or onset_tick < 1:
        raise ValueError("unknown condition or invalid onset tick")
    root = Path(root)
    limits = LimitsConfig.from_yaml(root / "configs/safety/limits.yaml")
    live = LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml")
    supervisor_cfg = SupervisorConfig.from_yaml(root / "configs/safety/supervisor.yaml")
    block = Block1Config.from_yaml(root / "configs/bringup/block1.yaml")
    clock = TickClock(1_000_000_000 // live.loop_hz)
    follower = MovingFollower(clock, condition, onset_tick, capture_clock=capture_clock)
    cfg = yaml.safe_load((root / "configs/data/sidecar.yaml").read_text())
    cfg.pop("schema_version")
    side = SidecarRobot(follower, **cfg, clock=follower.capture_clock)
    supervisor = Supervisor(SupervisorMachine(State.TELEOP_RECORD), supervisor_cfg, limits, live)
    monitor = ObservedLivenessMonitor(live)
    robot = GuardedRobot(
        side,
        limits.caps_for_mode("AUTONOMOUS", KEYS),
        liveness=monitor,
        supervisor=supervisor,
        slot_ns=supervisor.slot_ns,
        commissioning_profile="AUTONOMOUS",
        clock=clock,
    )
    feed = PolicyFeed(
        MovingPolicy(clock, condition, onset_tick, block.policy_feed.n_action_steps),
        supervisor,
        ranges={k: (0.0, 100.0) if "gripper" in k else (-90.0, 90.0) for k in KEYS},
        refill_at=int(block.chunk_inference.budget_factor * block.policy_feed.n_action_steps),
        grace_ticks=round(supervisor_cfg.policy_grace_s * live.loop_hz),
        blend=block.policy_feed.blend,
    )
    return BenchSession(clock, follower, side, supervisor, robot, feed, monitor)


def _age(row):
    stamp, snapshot = row.get("t_cam_wrist_left"), row.get("t_cam_snapshot")
    return None if stamp is None or snapshot is None else (snapshot - stamp) / 1e9


def summarize_trace(rows: list[dict], onset_tick: int) -> dict:
    """Reconstruct descriptive metrics from issued targets and observed positions alone."""
    if not rows or [r["tick"] for r in rows] != list(range(len(rows))):
        raise ValueError("trace must retain every ordered tick from zero")
    if not 0 < onset_tick < len(rows):
        raise ValueError("onset must have pre-fault and post-fault observations")
    keys = set(rows[0]["follower_before"])
    baseline = rows[onset_tick - 1]["follower_after"]
    travel = dict.fromkeys(sorted(keys), 0.0)
    excursion = dict.fromkeys(sorted(keys), 0.0)
    maximum, changed, oldest, oldest_moving, longest = 0.0, 0, None, None, 0
    first_hold, first_fault = None, None
    for row in rows:
        for field in ("follower_before", "follower_after", "applied"):
            values = row[field]
            if set(values) != keys or not all(math.isfinite(v) for v in values.values()):
                raise ValueError("incomplete or nonfinite joint observation")
        tick = row["tick"]
        if tick < onset_tick:
            continue
        state = row["supervisor_state"]
        # FAULT can traverse HOLD during the same dispatch; count the first nonstreaming stop.
        if first_hold is None and state in ("HOLD", "FAULT_LATCHED"):
            first_hold = tick - onset_tick
        if first_fault is None and state == "FAULT_LATCHED":
            first_fault = tick - onset_tick
        previous = rows[tick - 1]["applied"]
        moved = row["applied"] != previous
        changed += int(moved)
        for key in keys:
            travel[key] += abs(row["follower_after"][key] - row["follower_before"][key])
            excursion[key] = max(excursion[key], abs(row["follower_after"][key] - baseline[key]))
            if "gripper" not in key:
                maximum = max(maximum, excursion[key])
        sources = row.get("applied_source_ancestry", row["source_ancestry"])
        if sources and row["issue_outcome"] in ("sent", "held", "no_action"):
            age = max(tick - source["source_tick"] for source in sources)
            oldest = age if oldest is None else max(oldest, age)
            if moved:
                oldest_moving = age if oldest_moving is None else max(oldest_moving, age)
        longest = max(longest, row["identical_hash_run"])
    return {
        "ticks_to_hold": first_hold,
        "ticks_to_fault": first_fault,
        "changed_target_ticks_after_onset": changed,
        "max_joint_excursion_after_onset": maximum,
        "per_joint_total_travel_after_onset": travel,
        "per_joint_excursion_after_onset": excursion,
        "oldest_source_age_ticks_applied": oldest,
        "oldest_source_age_ticks_moving": oldest_moving,
        "identical_hash_run_max_after_onset": longest,
    }


def run_case(root: Path, condition: str, onset_tick: int, ticks: int) -> dict:
    """Run a complete deterministic case through actual production dispatch."""
    if type(ticks) is not int or ticks <= onset_tick:
        raise ValueError("ticks must extend beyond onset")
    session = make_session(root, condition, onset_tick)
    rows, applied_sources = [], []
    for _ in range(ticks):
        before = dict(session.follower.positions)
        before_reactions = len(session.supervisor.reactions)
        step = session.feed.step(session.robot)
        raw = session.side.last_tick
        if raw is None or raw["tick"] != step.tick:
            raise ValueError("production tick did not retain a completed sidecar observation")
        frame_hash = raw["cam_wrist_left_hash"]
        age = session.monitor.last_input.camera_age_s["wrist_left"]
        sources = [asdict(source) for source in step.sources]
        if step.issue_outcome == "sent":
            applied_sources = sources
        elif step.issue_outcome in ("park", "no_write", "unobserved"):
            applied_sources = []
        delivery = asdict(session.feed.deliveries[-1]) if step.arrived is not None else None
        rows.append(
            {
                "tick": step.tick,
                "clock_ns": session.clock(),
                "condition": condition,
                "fault_active": step.tick >= onset_tick and condition != "control",
                "camera_age_s": _age(raw),
                "monitor_camera_age_s": age if math.isfinite(age) else None,
                "frame_hash": frame_hash,
                "identical_hash_run": raw["cam_wrist_left_identical_hash_run"],
                "liveness_reaction": str(session.robot.liveness_reaction),
                "liveness_reasons": list(session.monitor.reasons),
                "supervisor_state": str(session.supervisor.state),
                "supervisor_reactions": session.supervisor.reactions[before_reactions:],
                "queue_depth": step.queued,
                "source_ancestry": sources,
                "applied_source_ancestry": list(applied_sources),
                "delivery": delivery,
                "requested": step.requested,
                "refused": list(step.refused),
                "proposal": dict(raw["a_raw"]),
                "applied": dict(raw["a_clamped"]),
                "follower_before": before,
                "follower_after": dict(session.follower.positions),
                "issue_outcome": step.issue_outcome,
            }
        )
        session.clock.advance()
    return {
        "condition": condition,
        "onset_tick": onset_tick,
        "ticks": ticks,
        "metrics": summarize_trace(rows, onset_tick),
        "trace": rows,
    }


def _aggregate(cases):
    result = {}
    for condition in CONDITIONS:
        selected = [c["metrics"] for c in cases if c["condition"] == condition]

        def bounds(key, selected=selected):
            values = [m[key] for m in selected if m[key] is not None]
            return {"min": min(values), "max": max(values)} if values else None

        result[condition] = {
            "cases": len(selected),
            "hold_cases": sum(m["ticks_to_hold"] is not None for m in selected),
            "fault_cases": sum(m["ticks_to_fault"] is not None for m in selected),
            **{
                key: bounds(key)
                for key in (
                    "ticks_to_hold",
                    "ticks_to_fault",
                    "changed_target_ticks_after_onset",
                    "max_joint_excursion_after_onset",
                    "oldest_source_age_ticks_moving",
                )
            },
        }
    return result


def run_bench(root: Path, output: Path, protocol_path: Path) -> dict:
    """Write the complete preregistered matrix, source snapshots and content manifest."""
    root, output, protocol_path = Path(root), Path(output), Path(protocol_path)
    if root.resolve() != Path(__file__).resolve().parents[3]:
        raise ValueError("source root must be the executing checkout")
    for relative in SOURCE_PATHS:
        if relative.startswith("src/") and relative.endswith(".py"):
            module = sys.modules.get(relative[4:-3].replace("/", "."))
            if (
                module is not None
                and Path(module.__file__).resolve() != (root / relative).resolve()
            ):
                raise ValueError("imported source is outside the executing checkout")
    protocol_bytes = protocol_path.read_bytes()
    protocol = json.loads(protocol_bytes)
    _check_protocol(protocol)
    if (
        protocol.get("camera_monitor_input") != "current_pending"
        or protocol["study_id"] == "production-feed-faults-v1"
    ):
        raise ValueError("the current camera monitor cannot produce the historical protocol")
    onsets = protocol["onset_ticks"]
    output.mkdir(parents=True, exist_ok=False)
    artifacts = {}

    def write(relative, data):
        path = output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        artifacts[relative] = _sha(data)

    write("protocol.json", protocol_bytes)
    for relative in (*protocol["config_paths"], *SOURCE_PATHS):
        write(f"inputs/{relative}", _member(root, relative).read_bytes())
    cases = []
    for condition in CONDITIONS:
        for onset in onsets:
            case = run_case(output / "inputs", condition, onset, protocol["ticks_per_case"])
            trace = case.pop("trace")
            relative = f"traces/{condition}-{onset:04d}.jsonl"
            write(relative, b"".join(_bytes(row) for row in trace))
            cases.append(case | {"trace_path": relative, "trace_sha256": artifacts[relative]})
    report = {
        "schema_version": 1,
        "study_id": protocol["study_id"],
        "scope": "SIMULATION_ONLY",
        "protocol_sha256": _sha(protocol_bytes),
        "conditions": _aggregate(cases),
        "cases": cases,
        "units": {
            "arm_joints": "degrees",
            "gripper": "LeRobot normalized position units",
            "max_joint_excursion_after_onset": "arm degrees only; excludes gripper coordinates",
            "time": "deterministic ticks and simulated nanoseconds",
        },
        "limitations": [
            "stub policy",
            "immediate fake follower",
            "no physical observation",
            "no wall-clock measurement",
            "no cage or contact geometry in this bench",
            "continued component dispatch after HOLD; a rollout slot exits and parks separately",
        ],
    }
    # Detect edits while the matrix runs; never publish a completed manifest for mixed inputs.
    for relative in (*CONFIG_PATHS, *SOURCE_PATHS):
        if _sha(_member(root, relative).read_bytes()) != artifacts[f"inputs/{relative}"]:
            raise ValueError("source or config changed during the run")
    write("report.json", _bytes(report))
    (output / "manifest.json").write_bytes(_bytes({"schema_version": 1, "sha256": artifacts}))
    return report


def _member(directory, name):
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("artifact path must stay inside the archive")
    path = directory / relative
    if not path.resolve().is_relative_to(directory.resolve()) or not path.is_file():
        raise ValueError("artifact missing or outside the archive")
    return path


def _check_protocol(protocol):
    if (
        protocol.get("schema_version") != 1
        or protocol.get("scope") != "SIMULATION_ONLY"
        or protocol.get("conditions") != list(CONDITIONS)
        or protocol.get("config_paths") != list(CONFIG_PATHS)
        or protocol.get("camera_monitor_input", "previous_completed")
        not in ("previous_completed", "current_pending")
    ):
        raise ValueError("protocol does not match the implemented component matrix")
    onsets, ticks = protocol.get("onset_ticks"), protocol.get("ticks_per_case")
    if (
        not isinstance(onsets, list)
        or type(ticks) is not int
        or not all(type(t) is int and 0 < t < ticks for t in onsets)
        or len(onsets) != len(set(onsets))
        or len(onsets) < 20
        or protocol.get("minimum_cases_per_condition") != 20
    ):
        raise ValueError("protocol needs distinct onset ticks and the minimum coverage")


def _validate_trace(rows, case, protocol, live, side):
    fields = set(protocol["per_tick_fields"]) | {"applied_source_ancestry"}
    prior_hash, identical = None, 0
    monitor = LivenessMonitor(LivenessConfig.model_validate(live))
    for tick, row in enumerate(rows):
        if (
            not fields <= row.keys()
            or type(row["tick"]) is not int
            or row["tick"] != tick
            or row["condition"] != case["condition"]
            or row["fault_active"]
            is not (tick >= case["onset_tick"] and case["condition"] != "control")
        ):
            raise ValueError("trace identity, fault onset or diagnostic coverage mismatch")
        if row["liveness_reaction"] not in set(Reaction) or row["supervisor_state"] not in set(
            State
        ):
            raise ValueError("unknown liveness reaction or supervisor state")
        slot_ns = 1_000_000_000 // live["loop_hz"]
        if type(row["clock_ns"]) is not int or row["clock_ns"] != tick * slot_ns:
            raise ValueError("trace clock differs from the enrolled deterministic clock")
        condition, onset = case["condition"], case["onset_tick"]

        def age_at(at, condition=condition, onset=onset, slot_ns=slot_ns):
            if condition == "frame_absent" and at >= onset:
                return None
            camera_tick = min(at, onset - 1) if condition == "camera_stopped" else at
            # Production camera seconds are converted back to integer nanoseconds.
            return (at * slot_ns - int((camera_tick * slot_ns / 1e9) * 1e9)) / 1e9

        current = protocol.get("camera_monitor_input") == "current_pending"
        expected_ages = (age_at(tick), age_at(tick if current else max(0, tick - 1)))
        for key, expected in zip(
            ("camera_age_s", "monitor_camera_age_s"), expected_ages, strict=True
        ):
            value = row[key]
            if (expected is None and value is not None) or (
                expected is not None
                and (
                    type(value) not in (int, float)
                    or not math.isfinite(value)
                    or not math.isclose(value, expected, rel_tol=0.0, abs_tol=1e-12)
                )
            ):
                raise ValueError("camera age does not match the declared input and fault")
        # All three fake cameras receive the same injected input. The ideal fixture
        # has no exhausted bus reads, in-tick overrun, or monitor-level policy stall.
        monitor_age = expected_ages[1]
        camera_ages = dict.fromkeys(CAMERAS, math.inf if monitor_age is None else monitor_age)
        reaction = monitor.observe(LivenessTick(camera_age_s=camera_ages))
        if row["liveness_reaction"] != reaction or row["liveness_reasons"] != list(monitor.reasons):
            raise ValueError("liveness reaction or reasons differ from the enrolled monitor input")
        if condition == "frame_absent" and tick >= onset:
            expected_hash = None
        else:
            frame_tick = (
                min(tick, onset - 1) if condition in ("camera_stopped", "frozen_content") else tick
            )
            samples = len(range(0, 8, side["frame_hash_stride"])) ** 2 * 3
            expected_hash = _sha(bytes([frame_tick % 256]) * samples)
        if row["frame_hash"] != expected_hash:
            raise ValueError("camera content does not match the declared fault injection")
        if tick >= onset and condition in ("policy_stall", "policy_death") and row["delivery"]:
            raise ValueError("policy delivered during the declared unavailable interval")
        if tick >= onset and condition == "policy_death" and row["requested"]:
            raise ValueError("dead policy accepted a request")
        delivery = row["delivery"]
        if delivery and condition == "refused_chunk" and tick >= onset:
            if any(a.get("left_shoulder_pan.pos") != 95.0 for a in delivery["actions"]):
                raise ValueError("refused-chunk injection is missing")
        if row["follower_after"] != row["applied"] or (
            tick and row["follower_before"] != rows[tick - 1]["follower_after"]
        ):
            raise ValueError("trace violates the declared immediate-follow plant")
        frame_hash = row["frame_hash"]
        if frame_hash is not None and (
            not isinstance(frame_hash, str)
            or len(frame_hash) != 64
            or any(c not in "0123456789abcdef" for c in frame_hash)
        ):
            raise ValueError("invalid frame hash")
        identical = identical + 1 if frame_hash is not None and frame_hash == prior_hash else 1
        if frame_hash is None:
            identical = 0
        if type(row["identical_hash_run"]) is not int or row["identical_hash_run"] != identical:
            raise ValueError("identical-frame diagnostic does not reconstruct")
        prior_hash = frame_hash
        for source in row["source_ancestry"]:
            if (
                type(source["source_tick"]) is not int
                or not 0 <= source["source_tick"] <= tick
                or source["horizon"] != tick - source["source_tick"]
            ):
                raise ValueError("selected source does not identify the current horizon")


def _validate_queue_trace(rows, block, *, require_receipt):
    """Independent finite queue replay from recorded delivery bytes, not PolicyFeed calls."""
    settings = block["policy_feed"]
    blend = None
    if settings["aggregate"] == "weighted_average":
        blend = (settings["blend_old_weight"], settings["blend_new_weight"])
    elif settings["aggregate"] != "latest_only":
        raise ValueError("unknown queue aggregation")
    refill_at = int(block["chunk_inference"]["budget_factor"] * settings["n_action_steps"])
    queue, pending, sequence, applied_sources = {}, None, 0, []
    for row in rows:
        tick, delivery = row["tick"], row["delivery"]
        alive = not (row["fault_active"] and row["condition"] == "policy_death")
        stalled = row["fault_active"] and row["condition"] == "policy_stall"
        should_deliver = pending is not None and alive and not stalled
        if (delivery is not None) != should_deliver:
            raise ValueError("delivery differs from the enrolled one-tick policy response")
        if delivery is not None:
            source = delivery["source_tick"]
            if delivery["arrival_tick"] != tick or pending != source or source >= tick:
                raise ValueError("delivery is not bound to an earlier outstanding request")
            # This fake starts work when the request is accepted and finishes and is taken
            # when the next logical tick runs. V1 did not record a separate receipt stamp.
            times = {"t_start_ns": rows[pending]["clock_ns"], "t_end_ns": row["clock_ns"]}
            if require_receipt or "t_taken_ns" in delivery:
                times["t_taken_ns"] = row["clock_ns"]
            if any(type(delivery.get(k)) is not int or delivery[k] != v for k, v in times.items()):
                raise ValueError("delivery timing differs from the enrolled request and receipt")
            pending = None
            actions = delivery["actions"]
            ahead = actions[tick - source :]
            disposition = (
                "empty"
                if not actions
                else "expired"
                if not ahead
                else "refused"
                if row["refused"]
                else "committed"
            )
            if delivery["disposition"] != disposition or delivery["refused"] != row["refused"]:
                raise ValueError("delivery screening status mismatch")
            if disposition == "committed":
                sequence += 1
                if delivery["commit_seq"] != sequence:
                    raise ValueError("queue revision order mismatch")
                replacement = {}
                for horizon, action in enumerate(actions):
                    at = source + horizon
                    if at < tick:
                        continue
                    ancestry = [{"commit_seq": sequence, "source_tick": source, "horizon": horizon}]
                    values = dict(action)
                    if blend is not None and at in queue:
                        prior, parents = queue[at]
                        values = {k: blend[0] * prior[k] + blend[1] * v for k, v in values.items()}
                        ancestry = parents + ancestry
                    replacement[at] = (values, ancestry)
                queue = replacement
            elif delivery["commit_seq"] is not None:
                raise ValueError("uncommitted delivery claims a queue revision")
        elif row["refused"]:
            raise ValueError("refusal without a delivered chunk")
        queue = {t: value for t, value in queue.items() if t >= tick}
        proposed, ancestry = queue.pop(tick, ({}, []))
        if proposed != row["proposal"] or ancestry != row["source_ancestry"]:
            raise ValueError("queue proposal or ancestry does not reconstruct")
        if len(queue) != row["queue_depth"]:
            raise ValueError("queue depth does not reconstruct")
        expected_request = (
            pending is None
            and alive
            and len(queue) <= refill_at
            and row["liveness_reaction"] != Reaction.SKIP_INFERENCE
        )
        if row["requested"] is not expected_request:
            raise ValueError(
                "accepted request differs from link availability and refill eligibility"
            )
        if expected_request:
            pending = tick
        outcome = (
            "held"
            if row["supervisor_state"] in ("HOLD", "FAULT_LATCHED")
            else ("sent" if proposed else "no_action")
        )
        if row["issue_outcome"] != outcome:
            raise ValueError("guard issue outcome conflicts with dispatch state")
        if outcome == "sent":
            applied_sources = ancestry
        elif tick and row["applied"] != rows[tick - 1]["applied"]:
            raise ValueError("held or empty queue changed the issued target")
        if row["applied_source_ancestry"] != applied_sources:
            raise ValueError("issued target ancestry does not reconstruct")


def verify_bench(directory: Path) -> dict:
    """Verify byte consistency and recompute metrics; this is not authentication."""
    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_bytes())
    for name, digest in manifest["sha256"].items():
        if _sha(_member(directory, name).read_bytes()) != digest:
            raise ValueError(f"artifact digest mismatch: {name}")
    report = json.loads(_member(directory, "report.json").read_bytes())
    protocol_bytes = _member(directory, "protocol.json").read_bytes()
    if _sha(protocol_bytes) != report["protocol_sha256"]:
        raise ValueError("protocol digest mismatch")
    protocol = json.loads(protocol_bytes)
    _check_protocol(protocol)
    if (
        report.get("schema_version") != 1
        or report.get("scope") != protocol["scope"]
        or report.get("study_id") != protocol["study_id"]
    ):
        raise ValueError("report identity differs from its protocol")
    block = yaml.safe_load(_member(directory, "inputs/configs/bringup/block1.yaml").read_text())
    live = yaml.safe_load(_member(directory, "inputs/configs/safety/liveness.yaml").read_text())
    side = yaml.safe_load(_member(directory, "inputs/configs/data/sidecar.yaml").read_text())
    required = {
        "report.json",
        "protocol.json",
        *(f"inputs/{p}" for p in (*CONFIG_PATHS, *SOURCE_PATHS)),
        *(c["trace_path"] for c in report["cases"]),
    }
    if manifest.get("schema_version") != 1 or set(manifest["sha256"]) != required:
        raise ValueError("manifest coverage differs from declared evidence")
    expected = {(c, t) for c in protocol["conditions"] for t in protocol["onset_ticks"]}
    found, total = set(), 0
    for case in report["cases"]:
        key = (case["condition"], case["onset_tick"])
        if key in found or key not in expected:
            raise ValueError("unexpected or duplicate case")
        found.add(key)
        data = _member(directory, case["trace_path"]).read_bytes()
        if _sha(data) != case["trace_sha256"]:
            raise ValueError("case trace digest mismatch")
        rows = [json.loads(line) for line in data.splitlines()]
        if len(rows) != protocol["ticks_per_case"] or len(rows) != case["ticks"]:
            raise ValueError("incomplete tick coverage")
        _validate_trace(rows, case, protocol, live, side)
        _validate_queue_trace(
            rows, block, require_receipt=protocol.get("camera_monitor_input") == "current_pending"
        )
        if summarize_trace(rows, case["onset_tick"]) != case["metrics"]:
            raise ValueError("metrics do not reconstruct from trace")
        total += len(rows)
    if found != expected or _aggregate(report["cases"]) != report["conditions"]:
        raise ValueError("incomplete case coverage or aggregate mismatch")
    return {
        "scope": "SIMULATION_ONLY",
        "cases": len(found),
        "ticks": total,
        "integrity": "INTERNALLY_CONSISTENT",
        "authenticity": "NOT_AUTHENTICATED",
        "manifest_sha256": _sha((directory / "manifest.json").read_bytes()),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--protocol", type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--out", type=Path)
    action.add_argument("--verify", type=Path)
    args = parser.parse_args(argv)
    if args.out is not None:
        run_bench(
            args.root,
            args.out,
            args.protocol or args.root / "docs/protocols/feed-fault-bench-v2.json",
        )
    print(json.dumps(verify_bench(args.verify or args.out), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
