"""Table 9 deliverable 2, stage 0. Simulated devices on the real paced supervisor thread.

Run from the repository root: python -m kedalion.sim.cpu_loop_bench --out cpu.json.
The full sample is 10,000 ticks per cage mode (November 10 proposal, section 1C).
Use --smoke-ticks for a separately labelled short run. A denied Mach scheduling
request stays in the report. This module opens no device and writes no exit record.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import yaml

from kedalion.bringup import rt_clock
from kedalion.bringup.config import Block1Config
from kedalion.bringup.eval_bundle import rollout_timing, timing_observations
from kedalion.bringup.policy_feed import PolicyFeed
from kedalion.bringup.policy_link import PolicyLink
from kedalion.bringup.supervision import Supervisor, SupervisorConfig
from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig, LivenessMonitor
from kedalion.safety.machine import SupervisorMachine
from kedalion.safety.states import State
from kedalion.sim.cage import CageChecker, CageConfig
from kedalion.sim.fake_devices import FakeBimanual, FakeBus, FakeCamera
from kedalion.sim.hygiene import ModelSettings
from kedalion.sim.model import (
    GRIPPER_FULL_SCALE,
    MOTORS,
    JointMapping,
    bimanual_model,
    file_sha256,
    lerobot_to_model,
    load_unit_maps,
)
from kedalion.sim.replay_residual_setup import compile_study_model
from kedalion.sim.study_inputs import config_snapshot

CONFIG_PATHS = (
    "configs/sim/cage.yaml",
    "configs/sim/joint_mapping.yaml",
    "configs/robots/rig.yaml",
    "configs/data/sidecar.yaml",
    "configs/safety/limits.yaml",
    "configs/safety/liveness.yaml",
    "configs/safety/supervisor.yaml",
    "configs/bringup/block1.yaml",
)

SAMPLE_TICKS = 10_000  # November 10 proposal, section 1C
OFFSET_M = (0.0, -0.4, 0.0)  # Simulation fixture from tests/sim/test_cage.py.


class _SimFollower(FakeBimanual):
    """Extend the two-key fixture to the twelve cage keys and rig-shaped in-memory RGB arrays."""

    def __init__(self, target, cameras):
        super().__init__()
        self.positions = dict(target)
        self.action_features = dict.fromkeys(target, float)
        self.left_arm.bus, self.right_arm.bus = FakeBus(MOTORS), FakeBus(MOTORS)
        self.cameras = {}
        for cfg in cameras:
            camera = FakeCamera()
            camera.latest_frame = np.zeros((cfg["height"], cfg["width"], 3), dtype=np.uint8)
            self.cameras[cfg["name"]] = camera

    def get_observation(self):
        observation = super().get_observation()
        for name, cam in self.cameras.items():
            with cam.frame_lock:
                cam.latest_timestamp = time.perf_counter()
                observation[name] = cam.latest_frame
        return observation


def _run(
    root: Path, model, mapping, ticks: int, prefilter: bool, lead_in: int, retain: bool
) -> dict:
    settings = root / "configs"
    cage = CageChecker(model, CageConfig.from_yaml(settings / "sim/cage.yaml"), prefilter=prefilter)
    target = dict.fromkeys(mapping.lerobot_keys(), 0.0)
    ranges = {}
    for i, (prefix, unit) in enumerate(mapping.arms):
        for j, motor in enumerate(MOTORS):
            key = f"{prefix}{motor}.pos"
            if motor == "gripper":
                ranges[key] = (0.0, GRIPPER_FULL_SCALE)
            else:
                joint = getattr(unit, motor)
                limits = model.jnt_range[i * len(MOTORS) + j]
                ranges[key] = tuple(
                    sorted(math.degrees((q - joint.offset_rad) / joint.scale) for q in limits)
                )

    rig = yaml.safe_load((settings / "robots/rig.yaml").read_text())
    fake = _SimFollower(target, rig["cameras"])
    side_cfg = yaml.safe_load((settings / "data/sidecar.yaml").read_text())
    side_cfg.pop("schema_version")
    side = SidecarRobot(fake, **side_cfg)
    limits = LimitsConfig.from_yaml(settings / "safety/limits.yaml")
    live = LivenessConfig.from_yaml(settings / "safety/liveness.yaml")
    supervisor_cfg = SupervisorConfig.from_yaml(settings / "safety/supervisor.yaml")
    # This machine exists only in memory. The operating state mirrors the hold-still bench.
    state = State.TELEOP_RECORD
    supervisor = Supervisor(SupervisorMachine(state), supervisor_cfg, limits, live)
    robot = GuardedRobot(
        side,
        limits.caps_for_mode("AUTONOMOUS", target),
        cage_check=lambda action: cage.check(lerobot_to_model(action, mapping)).response,
        liveness=LivenessMonitor(live),
        supervisor=supervisor,
        slot_ns=supervisor.slot_ns,
        commissioning_profile="AUTONOMOUS",
    )

    block = Block1Config.from_yaml(settings / "bringup/block1.yaml")
    rt = block.policy_feed
    n_actions = rt.n_action_steps
    link = PolicyLink(
        "kedalion.bringup.policy_link:hold_still", {"target": target, "n_action_steps": n_actions}
    )
    try:
        link.wait_ready()
        feed = PolicyFeed(
            link,
            supervisor,
            ranges=ranges,
            refill_at=int(block.chunk_inference.budget_factor * n_actions),
            grace_ticks=round(supervisor_cfg.policy_grace_s * live.loop_hz),
            blend=rt.blend,
        )

        def run(stop):
            pacer = rt_clock.Pacer(supervisor.slot_ns)
            rows, played = [], 0
            # Lead-in advances the real fake-device sidecar and supervisor tick counters.
            # PolicyFeed first requests a chunk only after this optional warm-up.
            for _ in range(lead_in):
                if stop.is_set():
                    raise KeyboardInterrupt
                robot.get_observation()
                robot.send_action(target)
                if robot.state != state:
                    raise ValueError(f"CPU bench interrupted in lead-in: {robot.state}")
                pacer.wait()
            for tick in range(lead_in, lead_in + ticks):
                if stop.is_set():
                    raise KeyboardInterrupt
                step = feed.step(robot)
                if robot.state != state or step.refused or side.last_tick["tick"] != tick:
                    raise ValueError(
                        f"CPU bench interrupted at tick {tick}: {robot.state}, "
                        f"{step.refused}, {robot.hold_reason}"
                    )
                (observation,) = timing_observations([side.last_tick])
                observation["tick"] = side.last_tick["tick"]
                rows.append(observation)
                played += int(step.played)
                pacer.wait()
            return rollout_timing(rows), played, rows

        (timing, played, observations), granted = rt_clock.clocked(
            run,
            period_s=1 / live.loop_hz,
            computation_s=rt.computation_s,
            constraint_s=rt.constraint_s,
            switch_interval_s=rt.switch_interval_s,
        )
    finally:
        link.close()
    return {
        **({"observations": observations} if retain else {}),
        "prefilter": prefilter,
        "mach_time_constraint_granted": granted,
        "ticks": timing["ticks"],
        "played": played,
        "loop_hz": live.loop_hz,
        "window": timing["window"],
        "percentile_method": timing["percentile_method"],
        **timing["arrival"],
    }


def _report(args, snapshot, digests):
    sim = snapshot / "configs/sim"
    cfg = ModelSettings.from_yaml(sim / "cage.yaml")
    model, model_inputs = compile_study_model(
        args.root / cfg.xml, cfg, loader=lambda path: bimanual_model(path, OFFSET_M)
    )
    units = load_unit_maps(sim / "joint_mapping.yaml")
    mapping = JointMapping.bimanual(units["left"], units["right"])
    return {
        "scope": "SIMULATION_ONLY",
        "sample": "SMOKE_ONLY" if args.smoke_ticks else "FULL",
        **model_inputs,
        "config_sha256": digests,
        "source_sha256": {
            **{
                name: file_sha256(sys.modules[name].__file__)
                for name in {
                    obj.__module__
                    for obj in (
                        rt_clock.clocked,
                        Block1Config,
                        rollout_timing,
                        PolicyFeed,
                        PolicyLink,
                        Supervisor,
                        GuardedRobot,
                        SidecarRobot,
                        LimitsConfig,
                        LivenessMonitor,
                        SupervisorMachine,
                        CageChecker,
                        FakeBimanual,
                        bimanual_model,
                        config_snapshot,
                        compile_study_model,
                    )
                }
            },
            "kedalion.sim.cpu_loop_bench": file_sha256(__file__),
        },
        "lead_in_ticks": args.lead_in_ticks,
        "placeholder_transform": {"right_base_offset_m": list(OFFSET_M), "right_base_yaw_rad": 0.0},
        "mapping_status": mapping.status(),
        "method": (
            "Host CPU, fixed target and in-memory follower buses and RGB arrays. "
            "Includes chunk delivery, screening and per-action cage. Excludes device I/O, "
            "camera decode, dataset encoding and learned inference."
        ),
        "runs": [
            _run(
                snapshot,
                model,
                mapping,
                args.smoke_ticks or SAMPLE_TICKS,
                mode,
                args.lead_in_ticks,
                args.retain_observations,
            )
            for mode in (False, True)
        ],
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path("."))
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--smoke-ticks", type=int)
    p.add_argument(
        "--lead-in-ticks",
        default=0,
        type=int,
        help="Paced hold-still fake-device ticks before the first policy request",
    )
    p.add_argument(
        "--retain-observations",
        action="store_true",
        help="Save each observed tick index, timestamps and timing-class markers",
    )
    args = p.parse_args(argv)
    if args.lead_in_ticks < 0:
        p.error("--lead-in-ticks must be nonnegative")
    if args.smoke_ticks is not None and not 0 < args.smoke_ticks < SAMPLE_TICKS:
        p.error(f"--smoke-ticks must be positive and less than {SAMPLE_TICKS}")
    if args.out.exists():
        p.error("output already exists")
    with config_snapshot(args.root, CONFIG_PATHS) as (snapshot, digests):
        report = _report(args, snapshot, digests)
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(report, f, separators=(",", ":"), allow_nan=False)
        f.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
