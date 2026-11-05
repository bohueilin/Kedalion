"""`kedalion qa`: Gate 1 over recorded episode sidecars, one gate record per episode."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex
from kedalion.gates.episode_qa import EpisodeQAConfig, evaluate_episode_dir, gate_record

DEFAULT_CONFIG = Path("configs/gates/episode_qa.yaml")


def register(subparsers: Any) -> None:
    """Add the qa subcommand to the kedalion argparse subparsers."""
    parser = subparsers.add_parser("qa", help="Gate 1: admit or quarantine recorded episodes")
    parser.add_argument("episodes", nargs="+", type=Path, help="sidecar directories")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--out", type=Path, default=None, help="directory for gate records")
    parser.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    """Exit 0 when every episode is admitted (PASS or CONDITIONAL), else 1."""
    config_sha256 = sha256_hex(args.config.read_bytes())
    cfg = EpisodeQAConfig.from_yaml(args.config)
    admitted = 0
    for episode_dir in args.episodes:
        result = evaluate_episode_dir(episode_dir, cfg)
        admitted += result.admitted
        reasons = ",".join(sorted({finding.id for finding in result.findings})) or "-"
        print(f"{episode_dir.name} {result.verdict} {reasons}")
        if args.out is not None:
            args.out.mkdir(parents=True, exist_ok=True)
            record = canonical_json_bytes(gate_record(result, config_sha256)) + b"\n"
            (args.out / f"{episode_dir.name}.gate1.json").write_bytes(record)
    total = len(args.episodes)
    print(f"recorded={total} admitted={admitted} quarantined={total - admitted}")
    return 0 if admitted == total else 1
