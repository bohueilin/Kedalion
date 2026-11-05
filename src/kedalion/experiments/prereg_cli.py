"""`kedalion prereg freeze|check`: freeze an ExperimentSpec before any rollout, or check a copy.

Exit codes: 0 frozen / matches; 1 FrozenSpecMismatch; 2 the input is not a valid spec.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from kedalion.experiments.spec import (
    ExperimentSpec,
    FrozenSpecMismatch,
    check_frozen,
    freeze,
    load_spec,
)


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("prereg", help="freeze or check a preregistered ExperimentSpec")
    actions = parser.add_subparsers(dest="prereg_action", required=True)
    freeze_parser = actions.add_parser("freeze", help="write the canonical frozen spec once")
    freeze_parser.add_argument("draft", type=Path, help="spec JSON (any formatting)")
    freeze_parser.add_argument("frozen", type=Path, help="target, e.g. experiments/<id>.json")
    freeze_parser.set_defaults(func=_freeze)
    check_parser = actions.add_parser("check", help="compare a spec with its frozen file")
    check_parser.add_argument("spec", type=Path, help="spec JSON, e.g. <bundle>/eval_spec.json")
    check_parser.add_argument("frozen", type=Path, help="the frozen preregistration file")
    check_parser.set_defaults(func=_check)


def _load(path: Path) -> ExperimentSpec | None:
    try:
        return load_spec(path)
    except (OSError, ValueError) as exc:
        print(f"invalid spec {path.name}: {type(exc).__name__}", file=sys.stderr)
        return None


def _freeze(args: argparse.Namespace) -> int:
    spec = _load(args.draft)
    if spec is None:
        return 2
    try:
        digest = freeze(spec, args.frozen)
    except FrozenSpecMismatch as exc:
        print(f"FrozenSpecMismatch: {exc}", file=sys.stderr)
        return 1
    print(digest)
    return 0


def _check(args: argparse.Namespace) -> int:
    spec = _load(args.spec)
    if spec is None:
        return 2
    try:
        digest = check_frozen(spec, args.frozen)
    except FrozenSpecMismatch as exc:
        print(f"FrozenSpecMismatch: {exc}", file=sys.stderr)
        return 1
    print(digest)
    return 0
