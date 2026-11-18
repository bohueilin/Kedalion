"""Publish and verify a single write-once, portable D-V preregistration receipt."""

import os
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from kedalion.bringup.grade_seal import utc_instant
from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads
from kedalion.sim.replay_residual_spec import ReplayResidualSpec, load_draft

SOURCE_ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "kedalion.replay-residual-freeze.v1"
COMMIT = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


def _source_commit() -> str:
    # Use the checkout containing this module even when invoked from an archive or another repo.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    result = subprocess.run(
        [
            "git",
            "-C",
            str(SOURCE_ROOT),
            "rev-parse",
            "--show-toplevel",
            "--verify",
            "HEAD^{commit}",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    lines = result.stdout.splitlines()
    if (
        result.returncode
        or len(lines) != 2
        or Path(lines[0]).resolve() != SOURCE_ROOT.resolve()
        or not COMMIT.fullmatch(lines[1])
    ):
        raise ValueError("freeze requires a source checkout with a committed Git HEAD")
    status = subprocess.run(
        [
            "git",
            "--no-optional-locks",
            "-C",
            str(SOURCE_ROOT),
            "status",
            "--porcelain",
            "--untracked-files=normal",
            "--",
            "src/kedalion",
            "pyproject.toml",
            "uv.lock",
        ],
        env=env,
        capture_output=True,
        check=False,
    )
    if status.returncode:
        raise ValueError("cannot verify the working tree at the source commit")
    if status.stdout:
        raise ValueError("cannot freeze with uncommitted package source or dependency metadata")
    return lines[1]


def _read(data: bytes) -> dict:
    row = strict_json_loads(data)
    if (
        not isinstance(row, dict)
        or set(row) != {"schema_id", "source_commit", "frozen_at_utc", "spec"}
        or row["schema_id"] != SCHEMA
    ):
        raise ValueError("invalid freeze receipt schema")
    if not isinstance(row["source_commit"], str) or not COMMIT.fullmatch(row["source_commit"]):
        raise ValueError("invalid receipt source commit")
    if utc_instant(row["frozen_at_utc"]) is None:
        raise ValueError("invalid receipt UTC freeze time")
    row["spec"] = ReplayResidualSpec.model_validate(row["spec"]).model_dump(mode="json")
    if data != canonical_json_line(row):
        raise ValueError("receipt must contain the complete canonical spec and one trailing LF")
    return row


def _freeze(args) -> int:
    spec = load_draft(args.draft).model_dump(mode="json")
    commit = _source_commit()
    data = canonical_json_line(
        {
            "schema_id": SCHEMA,
            "spec": spec,
            "source_commit": commit,
            "frozen_at_utc": datetime.now(UTC)
            .isoformat(timespec="microseconds")
            .replace("+00:00", "Z"),
        }
    )
    with TemporaryDirectory(prefix=".prereg-", dir=args.frozen.parent) as staging:
        staged = Path(staging) / "receipt"
        with staged.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            args.frozen.hardlink_to(staged)
        except FileExistsError:
            if args.frozen.is_symlink():
                raise ValueError("frozen destination is a symlink") from None
            data = args.frozen.read_bytes()
            existing = _read(data)
            if existing["source_commit"] != commit or canonical_json_line(
                existing["spec"]
            ) != canonical_json_line(spec):
                raise ValueError("destination already contains a different freeze") from None
    print(f"FROZEN sha256={sha256_hex(data)} source_commit={commit}")
    return 0


def verified_receipt(path: Path, digest: str) -> dict:
    """Check the exact receipt bytes against the independently retained digest."""
    data = path.read_bytes()
    if sha256_hex(data) != digest:
        raise ValueError("receipt SHA-256 differs from the independently retained digest")
    return _read(data)


def _check(args) -> int:
    row = verified_receipt(args.frozen, args.sha256)
    status = "chronology unchecked"
    if args.session_start:
        sessions = set(row["spec"]["development_sessions"]) | set(row["spec"]["held_out_sessions"])
        checked = set()
        for entry in args.session_start:
            name, _, stamp = entry.partition("=")
            instant = utc_instant(stamp)
            if name not in sessions or name in checked or instant is None:
                raise ValueError(f"expected one named UTC start per declared session: {entry}")
            if instant <= utc_instant(row["frozen_at_utc"]):
                raise ValueError(f"session {name} must start after the freeze")
            checked.add(name)
        if checked != sessions:
            raise ValueError(f"missing session starts: {', '.join(sorted(sessions - checked))}")
        status = f"chronology checked against {len(checked)} supplied starts"
    print(f"VERIFIED sha256={args.sha256} {status}")
    return 0


def register(subparsers) -> None:
    freeze = subparsers.add_parser("freeze", help="publish a complete spec and print its SHA-256")
    freeze.add_argument("draft", type=Path)
    freeze.add_argument("frozen", type=Path)
    freeze.set_defaults(func=_freeze)
    check = subparsers.add_parser("check", help="verify an independently retained SHA-256")
    check.add_argument("frozen", type=Path)
    check.add_argument("--sha256", required=True)
    check.add_argument("--session-start", action="append", metavar="ID=UTC")
    check.set_defaults(func=_check)
