"""Prepare an offline Table 9 replay-residual preregistration (D-V)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from kedalion.sim import replay_prereg_freeze
from kedalion.sim.replay_residual_spec import draft_template, load_draft


def _template(args: argparse.Namespace) -> int:
    print(json.dumps(draft_template(), indent=2))
    return 0


def _validate(args: argparse.Namespace) -> int:
    spec = load_draft(args.draft)
    print(f"VALID draft {spec.spec_id}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("template", help="print a blank owner draft to stdout").set_defaults(
        func=_template
    )
    validate = actions.add_parser("validate", help="check a draft without writing any files")
    validate.add_argument("draft", type=Path)
    validate.set_defaults(func=_validate)
    replay_prereg_freeze.register(actions)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (OSError, ValueError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
