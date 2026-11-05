"""`kedalion cage`: sim-only model hygiene and replay gate (appendix Table 9).

Run from the repository root; config paths are repo-relative. Replay input is JSONL, one object
per frame with LeRobot `.pos` keys (degrees; gripper 0-100); other keys are ignored.
Exit codes: 0 = hygiene passed / no violating frame; 1 = a hygiene check failed / at least one
violating frame; 2 = usage or input error, including a TBD-measure value the command needs.
Imports sit inside the handlers so that `kedalion --help` does not load MuJoCo.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DEFAULT_SIM_CONFIG = "configs/sim/cage.yaml"
DEFAULT_MAPPING = "configs/sim/joint_mapping.yaml"


class UsageError(ValueError):
    """Input the command cannot run without."""


def register(subparsers: Any) -> None:
    """Add `cage` to the parser built by kedalion.cli.main (argparse sub-parsers object)."""
    parser = subparsers.add_parser("cage", help="sim-only model hygiene and replay gate")
    actions = parser.add_subparsers(dest="cage_command", required=True)
    hygiene = actions.add_parser("hygiene", help="hash, zero warnings, zero-pose contacts, mass")
    hygiene.add_argument("--sim-config", default=DEFAULT_SIM_CONFIG)
    hygiene.set_defaults(func=run_hygiene)
    replay = actions.add_parser("replay", help="replay JSONL joint series through cage and limits")
    replay.add_argument("episodes", nargs="+", type=Path)
    replay.add_argument("--arms", choices=("bimanual", "left", "right"), required=True)
    replay.add_argument("--calibration", action="append", default=[], metavar="UNIT=PATH")
    replay.add_argument("--sim-config", default=DEFAULT_SIM_CONFIG)
    replay.add_argument("--mapping", default=DEFAULT_MAPPING)
    replay.add_argument("--base-offset-m", type=float, nargs=3, metavar=("X", "Y", "Z"))
    replay.add_argument("--right-yaw-rad", type=float)
    replay.add_argument("--payload-kg", type=float)
    replay.set_defaults(func=run_replay)


def _emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True))


def run_hygiene(args: argparse.Namespace) -> int:
    from kedalion.evidence.scope import scope_payload
    from kedalion.sim.hygiene import ModelSettings, hygiene_report
    from kedalion.sim.model import ModelCompileWarning

    try:
        report = hygiene_report(ModelSettings.from_yaml(args.sim_config))
    except ModelCompileWarning as exc:
        print(f"kedalion cage hygiene: compiler warning: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"kedalion cage hygiene: {exc}", file=sys.stderr)
        return 2
    _emit({**report, "evidence_scope": scope_payload()})
    return 0 if report["passed"] else 1


def _calibrations(pairs: list[str]) -> dict[str, Path]:
    out: dict[str, Path] = {}
    for pair in pairs:
        unit, sep, path = pair.partition("=")
        if not (sep and unit and path):
            raise UsageError(f"--calibration expects UNIT=PATH, got {pair!r}")
        out[unit] = Path(path)
    return out


def _build_replay(args: argparse.Namespace) -> dict[str, Any]:
    from kedalion.sim.cage import CageChecker, CageConfig
    from kedalion.sim.hygiene import ModelSettings
    from kedalion.sim.model import (
        JointMapping,
        bimanual_model,
        load_arm,
        load_unit_maps,
    )
    from kedalion.sim.replay_gate import (
        ReplayLimits,
        ReplaySettings,
        limits_from_calibration,
    )

    settings = ModelSettings.from_yaml(args.sim_config)
    replay = ReplaySettings.from_yaml(args.sim_config)
    units = load_unit_maps(args.mapping)
    calibrations = _calibrations(args.calibration)
    payload = replay.payload_kg if args.payload_kg is None else args.payload_kg
    if payload is None:
        raise UsageError("replay.payload_kg is TBD-measure; pass --payload-kg (0 for no object)")
    placement: dict[str, Any] = {"arms": args.arms}
    if args.arms == "bimanual":
        offset = settings.right_base_offset_m if args.base_offset_m is None else args.base_offset_m
        yaw = settings.right_base_yaw_rad if args.right_yaw_rad is None else args.right_yaw_rad
        if offset is None or yaw is None:
            raise UsageError(
                "model.right_base_offset_m / right_base_yaw_rad are TBD-measure; "
                "pass --base-offset-m X Y Z and --right-yaw-rad R"
            )
        model = bimanual_model(settings.xml, offset, yaw)
        mapping = JointMapping.bimanual(units["left"], units["right"])
        prefixes = {"left": "left_", "right": "right_"}
        placement |= {"right_base_offset_m": list(offset), "right_base_yaw_rad": yaw}
    else:
        model = load_arm(settings.xml)
        mapping = JointMapping.single(units[args.arms])
        prefixes = {args.arms: ""}
    missing = sorted(set(prefixes) - set(calibrations))
    if missing:
        raise UsageError(f"--calibration UNIT=PATH needed for {missing}")
    calib_range: dict[str, tuple[float, float]] = {}
    for unit, prefix in prefixes.items():
        calibration = json.loads(calibrations[unit].read_text(encoding="utf-8"))
        calib_range |= limits_from_calibration(calibration, prefix)
    limits = ReplayLimits(
        joint_mapping=mapping,
        calib_range=calib_range,
        rated_torque_nm=replay.rated_torque_nm,
        torque_joints=replay.torque_joints,
        grasp_site=replay.grasp_site,
        payload_kg=payload,
    )
    return {
        "settings": settings,
        "model": model,
        "limits": limits,
        "checker": CageChecker(model, CageConfig.from_yaml(args.sim_config)),
        "calibrations": {unit: calibrations[unit] for unit in prefixes},
        "placement": placement | {"payload_kg": payload},
    }


def run_replay(args: argparse.Namespace) -> int:
    from kedalion.evidence.canonical import canonical_digest
    from kedalion.evidence.scope import scope_payload
    from kedalion.sim.hygiene import provenance
    from kedalion.sim.model import ModelCompileWarning, file_sha256
    from kedalion.sim.replay_gate import claim_sentence, replay_episode, summarize

    try:
        run = _build_replay(args)
        episodes = []
        for path in args.episodes:
            lines = path.read_text(encoding="utf-8").splitlines()
            frames = [json.loads(line) for line in lines if line.strip()]
            episodes.append((path, replay_episode(frames, run["checker"], run["limits"])))
    except (KeyError, OSError, ValueError, ModelCompileWarning) as exc:
        print(f"kedalion cage replay: {exc}", file=sys.stderr)
        return 2
    limits = run["limits"]
    summary = summarize([report for _, report in episodes])
    prov = {
        **provenance(run["model"], run["settings"]),
        **run["placement"],
        "mapping_digest": canonical_digest(limits.joint_mapping.model_dump(mode="json")),
        "replay_limits_digest": canonical_digest(limits.model_dump(mode="json")),
        "cage_config_digest": canonical_digest(run["checker"].config.model_dump(mode="json")),
        "calibration_sha256": {u: file_sha256(p) for u, p in run["calibrations"].items()},
    }
    _emit(
        {
            "scope": "SIMULATION_ONLY",
            "evidence_scope": scope_payload(),
            "provenance": prov,
            "summary": summary,
            "claim": claim_sentence(summary, prov, limits.joint_mapping.status()),
            "episodes": [
                {"episode": str(path), "report": report.model_dump(mode="json")}
                for path, report in episodes
            ],
        }
    )
    return 0 if summary["m_frames_violating"] == 0 else 1
