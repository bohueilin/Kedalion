"""The `kedalion` command: one parser, subcommands contributed by registrar functions.

Each entry of REGISTRARS is "<module>:<function>". The function receives the subparsers
object, adds exactly one subcommand and sets `func` on it; `func(args)` returns the exit
code. Registrar modules keep optional imports (lerobot, serial, cv2, torch) inside their
handlers, so building the parser imports nothing optional (tests/boundary enforces this).
"""

from __future__ import annotations

import argparse
import importlib
from collections.abc import Sequence

from kedalion import __version__

REGISTRARS: tuple[str, ...] = (
    "kedalion.evidence.verify_cli:register",
    "kedalion.experiments.prereg_cli:register",
    "kedalion.gates.gate2_cli:register",
    "kedalion.gates.qa_cli:register",
    "kedalion.hardware.ports_cli:add_parser",
    "kedalion.sim.cage_cli:register",
    "kedalion.exit_cli:register",
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kedalion",
        description="Kedalion lab tools (evidence, gates, supervisor logic, simulation).",
    )
    parser.add_argument("--version", action="version", version=f"kedalion {__version__}")
    subparsers = parser.add_subparsers(title="commands", metavar="<command>")
    for entry in REGISTRARS:
        module_name, _, function_name = entry.partition(":")
        register = getattr(importlib.import_module(module_name), function_name)
        register(subparsers)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = getattr(args, "func", None)
    if handler is None:
        parser.print_help()
        return 2
    return int(handler(args))
