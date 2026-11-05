"""`kedalion verify BUNDLE_DIR`: integrity report for one sealed bundle.

Exit codes match tools/verify_bundle.py: 0 INTERNALLY_CONSISTENT, 1 INVALID_EVIDENCE,
2 usage error (argparse).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import canonical_json_line


def register(subparsers: Any) -> None:
    parser = subparsers.add_parser(
        "verify", help="check a sealed bundle's digests, SHA256SUMS and hash chains"
    )
    parser.add_argument("bundle_dir", type=Path)
    parser.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    problems = verify_bundle(args.bundle_dir)
    report = {
        "bundle": args.bundle_dir.name,
        "evidence_integrity": "INVALID_EVIDENCE" if problems else "INTERNALLY_CONSISTENT",
        "mismatches": problems,
    }
    sys.stdout.write(canonical_json_line(report).decode("utf-8"))
    return 1 if problems else 0
