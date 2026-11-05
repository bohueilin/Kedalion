"""`kedalion gate promotion|post-session <bundle>`: offline Gate 2 over stored bytes.

Prints the verdict JSON. Exit 0 only when the verdict admits the next step: promotion admits
PROVEN or CONDITIONAL (Table 8d guard 1); post-session admits PROVEN only (design D-13: the rung
moves on PROVEN). Exit 1 otherwise; 2 when the thresholds file is unreadable.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.gate2_thresholds import DEFAULT_THRESHOLDS_PATH, Gate2Thresholds
from kedalion.gates.post_session import evaluate_post_session
from kedalion.gates.promotion import evaluate_promotion
from kedalion.gates.verdicts import Gate2Verdict

ADMITS = {
    "promotion": (evaluate_promotion, {Gate2Verdict.PROVEN, Gate2Verdict.CONDITIONAL}),
    "post-session": (evaluate_post_session, {Gate2Verdict.PROVEN}),
}


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("gate", help="evaluate a Gate 2 bundle offline")
    kinds = parser.add_subparsers(dest="gate_kind", required=True)
    for kind in ADMITS:
        kind_parser = kinds.add_parser(kind, help=f"{kind} verdict over a sealed bundle")
        kind_parser.add_argument("bundle", type=Path)
        kind_parser.add_argument("--thresholds", type=Path, default=DEFAULT_THRESHOLDS_PATH)
        kind_parser.set_defaults(func=_run)


def _run(args: argparse.Namespace) -> int:
    try:
        thresholds = Gate2Thresholds.from_yaml(args.thresholds)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        print(
            f"unreadable thresholds {args.thresholds.name}: {type(exc).__name__}",
            file=sys.stderr,
        )
        return 2
    evaluate, admitted = ADMITS[args.gate_kind]
    result = evaluate(args.bundle, thresholds)
    print(canonical_json_bytes(result.to_json_dict()).decode("utf-8"))
    return 0 if result.verdict in admitted else 1
