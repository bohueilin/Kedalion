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
