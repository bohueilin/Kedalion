"""Public-text rules: banned claim words, local paths and private names (stdlib only).

Every tracked text file is public once the repository is. A banned claim word may appear
only inside a fenced code block of a Markdown file or on a line that carries ALLOW_MARKER
(verbatim quotes, policy text, self-tests). Local paths and private names have no exemption.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
from pathlib import Path
from typing import NamedTuple

ALLOW_MARKER = "claims-policy:allow"

# Machine-written files whose package names would trip the claim rules (a CA-bundle package).
CLAIMS_EXEMPT_PATHS: frozenset[str] = frozenset({"uv.lock"})

# Banned claim words (design H-10; plan hard rule 2). Each pattern starts with \b directly
# before its word, so this source text does not match itself. "live" and "compliance" are
# left to review because both have allowed senses.
CLAIM_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bcertif\w*",
        r"\bconformity\s+assessments?\b",
        r"\bsaf(?:e|ely|er|est)\b",
        r"\bsecure(?:d|ly)?\b",
        r"\bguarantee[ds]?\b",
        r"\bproduction[\s-]+(?:ready|grade)\b",
        r"\btraction\b",
        r"\bcustomer[\s-]+owned\b",
        r"\bphysical[\s_-]*ai\b",
    )
)

# Absolute user, scratch and volume paths. The bracketed letters keep this source text
# from matching itself.
LOCAL_PATH_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern)
    for pattern in (
        r"(?<![\w.-])/(?:Users|home)/[\w.-]+",
        r"(?<![\w.-])/privat[e]/(?:tmp|var)/",
        r"(?<![\w.-])/var/folder[s]/",
        r"(?<![\w.-])/tm[p]/",
        r"(?<![\w.-])/Volume[s]/",
        r"(?<![\w~])~[/](?![.])",
        r"\b[A-Za-z]:\\Users\\",
    )
)

# SHA-256 of the lowercase names of private repositories, folders and documents that
# design section 7 removes from public text. Hashed so this repository does not spell them;
# a short name's digest confirms a guess, so this is a leak check, not secrecy.
PRIVATE_TERM_SHA256: frozenset[str] = frozenset(
    {
        "084328c53a9de563b83b23b6f500521ff442af7cfe60f104574c2c8cce22cf2a",
        "461faf9c71ccdfff0d4dc5af11e3e7c097e88f9ab585739da2232aeb7748bd89",
        "4e2db3ede20af96a2b9ed922248673cb8e954455e795d90566d5d0644ca0a885",
        "58daae66bd9262a21f98d8ef1692f97a7a0572d78bbf75f67c71682fa3fc2da4",
        "8ac43d6a17b72a4b813bae3663796b51e6fbd7495c149be0e6eb672f87f22fe5",
        "9ad6e8acb1afa74eb24bb05297401aa088ae3026d4deb8ca0e6d48c1e2e661d5",
    }
)

_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_TOKEN = re.compile(r"[a-z0-9_]+(?:-[a-z0-9_]+)*")


class Hit(NamedTuple):
    line: int
    kind: str  # "claim" | "fence" | "local-path" | "private-name"
    detail: str


def _prose_lines(text: str, markdown: bool) -> tuple[list[tuple[int, str]], list[Hit]]:
    """Lines outside fenced code (Markdown only), plus a hit for an unclosed fence."""
    prose: list[tuple[int, str]] = []
    fence: str | None = None
    fence_line = 0
    for number, line in enumerate(text.splitlines(), start=1):
        match = _FENCE.match(line) if markdown else None
        if fence is None:
            if match:
                fence, fence_line = match.group(1), number
            else:
                prose.append((number, line))
        elif match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence):
            if line.strip() == match.group(1):
                fence = None
    unclosed = [Hit(fence_line, "fence", "unclosed code fence")] if fence else []
    return prose, unclosed


def claim_violations(text: str, *, markdown: bool) -> list[Hit]:
    prose, hits = _prose_lines(text, markdown)
    for number, line in prose:
        if ALLOW_MARKER in line:
            continue
        for pattern in CLAIM_PATTERNS:
            hits.extend(Hit(number, "claim", m.group(0)) for m in pattern.finditer(line))
    return sorted(hits)


def local_path_violations(text: str) -> list[Hit]:
    return [
        Hit(number, "local-path", m.group(0))
        for number, line in enumerate(text.splitlines(), start=1)
        for pattern in LOCAL_PATH_PATTERNS
        for m in pattern.finditer(line)
    ]


def _candidates(token: str) -> set[str]:
    parts = token.split("-")
    return {"-".join(parts[i:j]) for i in range(len(parts)) for j in range(i + 1, len(parts) + 1)}


def private_term_violations(text: str, digests: frozenset[str] = PRIVATE_TERM_SHA256) -> list[Hit]:
    hits: list[Hit] = []
    for number, line in enumerate(text.splitlines(), start=1):
        for token in _TOKEN.findall(line.lower()):
            for candidate in sorted(_candidates(token)):
                digest = hashlib.sha256(candidate.encode("utf-8")).hexdigest()
                if digest in digests:
                    hits.append(Hit(number, "private-name", f"sha256:{digest[:12]}"))
    return hits


def _git(root: Path, *args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True).stdout


def _decode_text(data: bytes) -> str | None:
    """UTF-8 text, or None for binary content (a NUL byte or invalid UTF-8)."""
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def scan_text(rel_path: str, text: str) -> list[str]:
    hits = local_path_violations(text) + private_term_violations(text)
    if rel_path not in CLAIMS_EXEMPT_PATHS:
        hits += claim_violations(text, markdown=rel_path.endswith(".md"))
    return [f"{rel_path}:{hit.line}: {hit.kind}: {hit.detail}" for hit in sorted(hits)]


def scan_repo(root: Path) -> list[str]:
    """Scan every tracked file and every untracked file that .gitignore does not exclude."""
    listing = _git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    problems: list[str] = []
    for rel_path in sorted({os.fsdecode(item) for item in listing.split(b"\0") if item}):
        path = root / rel_path
        if path.is_symlink():
            text: str | None = os.readlink(path)
        elif path.is_file():
            text = _decode_text(path.read_bytes())
        else:
            continue  # deleted from the working tree but still in the index
        if text is not None:
            problems += scan_text(rel_path, text)
    return problems


def scan_history(root: Path) -> list[str]:
    """Scan every blob reachable from any ref: a public flip publishes the whole history."""
    problems: list[str] = []
    seen: set[tuple[str, str]] = set()
    for commit in _git(root, "rev-list", "--all").decode("ascii").split():
        for entry in _git(root, "ls-tree", "-r", "-z", commit).split(b"\0"):
            if not entry:
                continue
            meta, raw_path = entry.split(b"\t", 1)
            _mode, kind, blob = meta.decode("ascii").split()
            rel_path = os.fsdecode(raw_path)
            if kind != "blob" or (rel_path, blob) in seen:
                continue
            seen.add((rel_path, blob))
            text = _decode_text(_git(root, "cat-file", "blob", blob))
            if text is not None:
                problems += [f"{commit[:12]} {p}" for p in scan_text(rel_path, text)]
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m kedalion.public_text",
        description="Report banned claim words, local paths and private names in public text.",
    )
    parser.add_argument("--root", type=Path, default=Path("."), help="repository root")
    parser.add_argument("--history", action="store_true", help="scan every commit instead")
    args = parser.parse_args(argv)
    problems = scan_history(args.root) if args.history else scan_repo(args.root)
    for problem in problems:
        print(problem)
    print(f"public text: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
