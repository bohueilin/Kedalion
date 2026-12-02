"""Guarded device of the rollout driver: GuardedRobot(SidecarRobot(BiSOFollower)).

Ports are resolved by USB serial at every start (Table 1.27); the energize preconditions and the
session's e-stop test are checked before the follower is connected (plan rule 4), and
guarded_session.preflight refuses without the Week-0 row-15 records or with a TBD-measure value
in the follower manifests or in the session registers of the mode and of PARK. AUTONOMOUS mode
refuses to start without the cage check of G6 (CageChecker on bimanual_model, targets mapped by
lerobot_to_model; the per-unit joint mapping must be identified, Table 8a S9). The e-stop MCU
link (`link`) gives the enabling input (pedal line "EN,1") and the monitoring contact (open
latches E_STOP_ACTIVE) and sends the D-08 heartbeat, fed by every tick (docs/protocols/
week0-gate.md). Every tick feeds G5's LivenessMonitor (Table 5). connect() then sets the serial
timeouts, writes back the Table 2 values lerobot's configure() overwrote with the mode's D-09
session registers (Acceleration 100 in AUTONOMOUS) and reads every register back (Table 8d
guard 7), and takes G5's machine from IDLE through ARM and ARM_AUTO to AUTONOMOUS_SUPERVISED:
the READY guards are computed here, the ARMED guards eval_cli checked come from its armed-guards
file for this session, and the enabling input and the register read-back are checked here. Any
refused guard stops before the first action. disconnect() after the e-stop reports the servos'
silence instead of raising. follower_ranges() gives the joint range of each follower key from
its calibration file (G6's limits_from_calibration), for the chunk screening of
kedalion.bringup.policy_feed.
"""

from __future__ import annotations

import json
from pathlib import Path

import yaml
from serial.tools import list_ports

from kedalion.bringup.evaluation import LAUNCHER_GUARDS, hw_session_failure
from kedalion.bringup.gate import require_energize
from kedalion.bringup.limits import caps_for_mode
from kedalion.bringup.liveness_ticks import NS_PER_S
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
    releaser,
    restore_registers,
    start_supervisor,
)
from kedalion.lerobot_adapters.rig_lerobot import build_configs
from kedalion.lerobot_adapters.session_end import (
    cleanup_steps,
    close_partial_followers,
    shutdown_confirmed,
)
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from kedalion.safety.liveness import LivenessConfig, LivenessMonitor
from kedalion.safety.machine import GuardFailed
from kedalion.safety.states import State


def build_cage_check(root: Path):
    """S9 cage over G6 (kedalion.sim): ModelSettings (model section; the measured base-to-base
    transform), CageConfig (cage section), load_unit_maps + JointMapping.bimanual
    (configs/sim/joint_mapping.yaml), bimanual_model(xml, offset, yaw), CageChecker(model,
    config).check(qpos).response, lerobot_to_model over LeRobot `<arm>_<motor>.pos` keys.
    Refuses while the base transform is TBD-measure."""
    from kedalion.bringup.joint_map import require_identified_unit
    from kedalion.sim.cage import CageChecker, CageConfig
    from kedalion.sim.hygiene import ModelSettings
    from kedalion.sim.model import JointMapping, bimanual_model, lerobot_to_model, load_unit_maps

    sim_config = root / "configs/sim/cage.yaml"
    settings = ModelSettings.from_yaml(sim_config)
    if settings.right_base_offset_m is None or settings.right_base_yaw_rad is None:
        raise ValueError(f"{sim_config}: model.right_base_offset_m / right_base_yaw_rad are TBD")
    units = load_unit_maps(root / "configs/sim/joint_mapping.yaml")
    mapping = JointMapping.bimanual(units["left"], units["right"])
    for side in ("left", "right"):
        require_identified_unit(root, side, units[side])
    model = bimanual_model(
        root / settings.xml, settings.right_base_offset_m, settings.right_base_yaw_rad
    )
    checker = CageChecker(model, CageConfig.from_yaml(sim_config))

    def check(target: dict[str, float]) -> str:
        return checker.check(lerobot_to_model(target, mapping)).response

    return check


def follower_ranges(root: Path) -> dict[str, tuple[float, float]]:
    """`<arm>_<motor>.pos` -> (low, high) in LeRobot units from both follower calibrations."""
    from lerobot.utils.constants import HF_LEROBOT_CALIBRATION  # utils/constants.py:76-77

    from kedalion.bringup.calibration import calibration_file
    from kedalion.sim.replay_gate import limits_from_calibration

    rig = RigConfig.from_yaml(root / "configs/robots/rig.yaml")
    ranges: dict[str, tuple[float, float]] = {}
    for side in ("left", "right"):
        path = calibration_file(Path(HF_LEROBOT_CALIBRATION), "robot", f"{rig.robot_id}_{side}")
        ranges |= limits_from_calibration(json.loads(path.read_bytes()), prefix=f"{side}_")
    return ranges


class KedalionGuarded(GuardedRobot):
    def __init__(self, config) -> None:
        from lerobot.robots import make_robot_from_config

        root = Path(config.root)
        self._preconditions = (
            root,
            config.supervising_human,
            Path(config.session_dir),
            config.session_id,
        )
        preflight(root, config.mode)
        rig = RigConfig.from_yaml(root / "configs/robots/rig.yaml")
        ports_path = root / "configs/robots/ports.yaml"
        ports = bind_ports(load_port_identities(ports_path), list_ports.comports())
        inner = make_robot_from_config(build_configs(rig, ports)[0])
        sidecar_cfg = yaml.safe_load(
            (root / "configs/data/sidecar.yaml").read_text(encoding="utf-8")
        )
        sidecar = SidecarRobot(
            inner,
            sidecar_cfg["status_every_ticks"],
            sidecar_cfg["telemetry_every_ticks"],
            sidecar_cfg["telemetry_registers"],
        )
        session = Path(config.session_dir)
        k = len(list((session / "sidecar").glob("rollout_*.jsonl"))) if session.is_dir() else 0
        self.config, self.rollout_index = config, k
        self._connect_attempted = False
        cage = build_cage_check(root) if config.mode == "AUTONOMOUS" else None
        live = LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml")
        super().__init__(
            sidecar,
            caps_for_mode(root / "configs/safety/limits.yaml", config.mode, inner.action_features),
            cage_check=cage,
            # Table 5 liveness every tick: bus absent 2 ticks, slot overruns, camera age > 150 ms
            # -> HOLD, ahead of lerobot's 500 ms read_latest timeout (Table 8e rows 5 and 6).
            liveness=LivenessMonitor(live),
            enable_input=lambda: self.link.pedal_held,
            slot_ns=NS_PER_S // live.loop_hz,
        )

        sidecar.open_sidecar(session / "sidecar" / f"rollout_{k:06d}.jsonl", "rollout", k)
        try:
            self.link = heartbeat(root)  # pedal state and the D-08 heartbeat
        except BaseException as error:
            with cleanup_steps(error) as attempt, attempt():
                sidecar.close_sidecar()
            raise

    def _armed_guards(self) -> dict[str, bool]:
        """Recheck launcher guards and current HW_SESSION scope before connecting and arming."""
        if self.config.mode != "AUTONOMOUS":
            return {}
        try:
            record = json.loads(Path(self.config.armed_guards).read_bytes())
            scope = record["scope"]
            failure = hw_session_failure(
                record["authorization"],
                checkpoint_digest=self.config.checkpoint_sha256,
                task=scope["task"],
                ic_id=scope["ic_id"],
                supervising_human=self.config.supervising_human,
            )
            if (
                failure
                or record["session_id"] != self.config.session_id
                or scope["checkpoint_digest"] != self.config.checkpoint_sha256
                or scope["supervising_human"] != self.config.supervising_human
            ):
                raise ValueError("authorization does not cover this connection")
            guards = {name: value is True for name, value in record["guards"].items()}
            if not all(guards.get(name, False) for name in LAUNCHER_GUARDS):
                raise ValueError("launcher guards are incomplete")
        except (OSError, TypeError, ValueError, KeyError) as error:
            raise RuntimeError("HW_SESSION or armed guards invalid for this connection") from error
        return guards

    @property
    def connect_attempted(self) -> bool:
        """The follower connect call began, including a partially connected dual-arm device."""
        return self._connect_attempted

    def connect(self, calibrate: bool = False) -> None:
        root, human, session, session_id = self._preconditions
        require_energize(root, human, session_dir=session, session_id=session_id, tier="block1")
        self._armed_guards()  # authorization may have expired while the policy was loading
        self._connect_attempted = True
        super().connect(calibrate=False)
        inner = self.inner.inner
        mode, k = self.config.mode, self.rollout_index
        apply_timeouts(root, inner)
        restore_registers(root, inner, mode, session / "registers" / f"rollout_{k:06d}.json")
        cfg = SupervisorConfig.from_yaml(root / "configs/safety/supervisor.yaml")
        guards = ready_guards(self.inner.read_telemetry(), cfg, calibration_matches(root))
        guards |= self._armed_guards()
        guards |= {"registers_match_manifest": True, "enabling_input_held": self.link.pedal_held}
        start = State.AUTONOMOUS_SUPERVISED if mode == "AUTONOMOUS" else State.TELEOP_RECORD
        log = session / "transitions" / f"rollout_{k:06d}.jsonl"
        try:
            supervisor = start_supervisor(root, log, start, guards, cfg)
        except GuardFailed as error:
            raise RuntimeError(f"not armed: {error}") from error
        self.supervise(
            supervisor,
            releaser(inner),
            mode_writer(root, inner),
            estop_open=lambda: self.link.monitor_closed is False,  # Table 8a S1 contact
            on_tick=self.link.feed,
        )

    def disconnect(self) -> None:
        try:
            super().disconnect()
        except ConnectionError as error:  # after the e-stop the servos no longer answer
            print(f"disconnect after the e-stop: {error}")
            if shutdown_confirmed(self, self.link):
                close_partial_followers(self.inner.inner)
        finally:
            self.link.close()
