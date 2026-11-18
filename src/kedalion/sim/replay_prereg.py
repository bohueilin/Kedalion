"""Prepare an offline Table 9 replay-residual preregistration (D-V)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from kedalion.sim import replay_prereg_freeze
from kedalion.sim.replay_residual_spec import draft_template, load_draft
from kedalion.sim.replay_study_inputs import ALIGNMENT_RULE, SEGMENT_RULE, SOURCE_RULE


def _template(args: argparse.Namespace) -> int:
    draft = draft_template()
    if args.scorer_rules:
        draft.update(
            source_rule=SOURCE_RULE, segment_rule=SEGMENT_RULE, alignment_rule=ALIGNMENT_RULE
        )
    print(json.dumps(draft, indent=2))
    return 0


def _validate(args: argparse.Namespace) -> int:
    spec = load_draft(args.draft)
    print(f"VALID draft {spec.spec_id}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    template = actions.add_parser("template", help="print an owner draft to stdout")
    template.add_argument(
        "--scorer-rules", action="store_true", help="pre-fill the three supported replay rule IDs"
    )
    template.set_defaults(func=_template)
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
