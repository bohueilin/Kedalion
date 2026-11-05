## G1. Bootstrap, repository identity and boundary tests

This group creates the Kedalion repository on the workstation, locks its Python 3.12 environment and puts in place the checks every later group relies on: the `kedalion` command with its subcommand registrars; the public-text rules (banned claim words with fenced-code and `claims-policy:allow` exemptions, local paths, hashed private names) applied to the working tree and to the full history; the test that the core never imports lerobot, serial or cv2; README lines 1-2, LICENSE, NOTICE and AGENTS.md; the CI workflow; ADR-0001 to ADR-0003; the redacted public copy of the design; and the copy of this plan. It ends with three outward-facing actions, each behind its own STOP gate: creating the private GitHub repository, pushing, and the D-03 visibility flip. No G1 step touches hardware or energizes a servo. Every command after Task 1.1 Step 1 runs from the repository root (`cd Kedalion`).

**Interfaces added** (used by later groups):
- `kedalion.cli.REGISTRARS: tuple[str, ...]` — entries `"<module>:<function>"`. Contract: `register(subparsers) -> None` adds exactly one subcommand and calls `parser.set_defaults(func=handler)`; `handler(args: argparse.Namespace) -> int` returns the exit code. A registrar module keeps optional imports (lerobot, serial, cv2, torch) inside its handler, because `kedalion --help` imports every registrar and `tests/boundary/test_core_imports.py` runs it behind an import blocker. Each group adds its subcommand by appending one entry (for example `"kedalion.evidence.cli:register"`; the module name is the owning group's choice).
- `kedalion.cli.build_parser() -> argparse.ArgumentParser`.
- `kedalion.public_text`: `ALLOW_MARKER`, `CLAIM_PATTERNS`, `LOCAL_PATH_PATTERNS`, `PRIVATE_TERM_SHA256`, `CLAIMS_EXEMPT_PATHS`, `Hit(line, kind, detail)`, `claim_violations(text, *, markdown) -> list[Hit]`, `local_path_violations(text) -> list[Hit]`, `private_term_violations(text, digests=PRIVATE_TERM_SHA256) -> list[Hit]`, `scan_text(rel_path, text) -> list[str]`, `scan_repo(root) -> list[str]`, `scan_history(root) -> list[str]`, `main(argv=None) -> int` (run as `uv run python -m kedalion.public_text [--root DIR] [--history]`). Stdlib only, so it is core.
- pytest markers `hardware`, `mps`, `slow`, registered under `--strict-markers`. Every test module under `tests/hardware/` sets `pytestmark = pytest.mark.hardware` or decorates every test with it; `tests/boundary/test_ci_and_markers.py` fails otherwise.

**Deviations from the brief, with the reason for each:**
1. `dev` (pytest, ruff) is a PEP 735 dependency group, not an extra. With a group, the brief's own commands work as written: `uv sync` installs core + dev and `uv run pytest` finds pytest; CI's `uv sync --locked` installs no extra, so no torch (computed in the G1 scratch run: a fresh clone installs 22 packages, none of torch, lerobot, opencv-python-headless or pyserial).
2. The `robot` extra is `lerobot[feetech,core_scripts]==0.6.1` and a `train` extra `lerobot[feetech,core_scripts,training]==0.6.1` is added: `lerobot[feetech]` alone cannot run `lerobot-record` (it needs `datasets`) or `lerobot-train` (it needs `accelerate`) (doc-stated, facts-lerobot.md section 1, lerobot v0.6.1 `src/lerobot/datasets/lerobot_dataset.py:21` and `src/lerobot/scripts/lerobot_train.py:231`); this matches design 4.6 and appendix Table 3 "Install".
3. The claim rules also catch inflections (for example the comparative and superlative forms and the "-d"/"-ly" forms) and the two words of the banned category term written without a separator, which is also the umbrella folder's name (design section 7 and 4.7). The words "live" and "compliance" from design H-10 are not machine-checked because both have allowed senses; review covers them.
4. The local-path rule flags absolute home, scratch, temporary-folder and mounted-volume paths, a Windows user path, and a home-relative path to a visible folder; a home-relative dot-folder (such as a cache folder) and device paths are allowed. Other groups' prose lands in `docs/plans/` through Task 1.10, so it must pass the same rule.
5. In the design copy, four lines carry the allow marker: the F27 row (it quotes the v1.0 wording defect) and the honesty-policy lines H-2, H-8 and H-10. Design section 7 names "the lines that quote v1.0 defects and the H-10 policy lines"; H-2 and H-8 state the same policy and cannot be reworded without changing the owner's honesty boundary. The copy's own section-7 paragraph is updated to say exactly this.

**Facts this group relies on** (label, source):
- Local uv 0.9.26 with uv-managed CPython 3.12.12; `git init` would create `master` because `init.defaultBranch` is unset; the gh token carries the `repo` and `workflow` scopes. computed, facts-sim-env.md section 2.
- hatchling needs `[tool.hatch.build.targets.wheel] packages = ["src/kedalion"]` because the distribution name differs from the package name. computed, facts-sim-env.md section 0 item 12.
- numpy must stay inside lerobot 0.6.1's bound `>=2.0.0,<2.3.0`. doc-stated, facts-sim-env.md section 0 item 2.
- ruff 0.17.3 enables 407 rules by default, so the plan pins ruff and selects `B, E, F, I, UP, W`. computed, facts-sim-env.md section 2.5.
- `astral-sh/setup-uv` v10.3.3 is commit `68559e99cc807c1eb7e9238fd43a15bba460eec2` and has no floating major tag; `actions/checkout` v7.0.1 is commit `3d3c42e5aac5ba805825da76410c181273ba90b1`. doc-stated and computed, facts-sim-env.md section 2.4.
- `uv lock` of this pyproject resolved 123 packages (lerobot 0.6.1, torch 2.11.0, numpy 2.2.6, mujoco 3.17.0, pydantic 2.14.2, pytest 9.2.0, ruff 0.17.3). computed, G1 scratch run 2026-11-04; later upstream releases can change the count.
- The Apache-2.0 text at `https://www.apache.org/licenses/LICENSE-2.0.txt` is 11358 bytes with SHA-256 `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`. computed, fetched 2026-11-04.
- Design proposal v0.2 as approved is 645 lines with SHA-256 `1c2544699bff822102d22d4603185eb36b9ec74fb3b2e6b1d9a3c0fc0440a0ad`; the redaction of Task 1.9 yields SHA-256 `e0efb7bd4e717d7acb17f046390bbac98305c64a4b87b5d2afc07cb353a994fb`. computed 2026-11-04.
- Hermes@5c44823 is Apache-2.0; Hephaestus@73b3111 has no license file. doc-stated, facts-contracts.md section 0.
- `gh repo create` takes `--private --source --remote --description`; `gh repo edit --visibility` requires `--accept-visibility-change-consequences`; `gh run list` takes `--commit`; `gh run watch` takes `--exit-status`. doc-stated, `gh` 2.98.0 `--help`.

**Unverified in this group (the check that settles each):**
- setup-uv installs uv 0.9.26 and both runners pass. Settled by the first CI run (Task 1.12).
- The owner's approval date, written as 2026-11-04 in the ADRs and in the design copy's note. Settled by the date of the owner's approval message. If it differs, change the three ADRs (Task 1.8) and the `NOTE` of the redaction script (Task 1.9), then set `OUTPUT_SHA256` to the digest the script prints, after reading the diff.
- The folder under which the owner saved this plan (Task 1.10 assumes the index `2026-11-04-kedalion-plan-index.md` and the parts `2026-11-04-kedalion-plan-G1.md` to `-G7.md` in the proposal folder). Settled by asking the owner.
- `gh repo create` and `gh repo edit` success messages. Settled when Tasks 1.11 and 1.13 run; the plan checks the result with `gh repo view` instead of the message text.

---

### Task 1.1: Local repository, license and locked environment

**Files:**
- Create: `LICENSE`, `.python-version`, `.gitignore`, `pyproject.toml`, `src/kedalion/__init__.py`, `tests/unit/test_version.py`
- Generated: `uv.lock`

**Step 1: Create the repository folder**

Work in the umbrella folder chosen in D-10, the folder that also holds `manipulation-lab-proposal-2026-11-03/`.

```bash
mkdir Kedalion
cd Kedalion
git init -b main
uv --version
```

Expected: `Initialized empty Git repository in` followed by the new folder's `.git/` path, then `uv 0.9.26 (Homebrew 2026-01-15)` (computed, facts-sim-env.md section 2). If uv prints another version, note it for Task 1.7 Step 3.

**Step 2: Add the Apache-2.0 license text**

```bash
curl -fsSL https://www.apache.org/licenses/LICENSE-2.0.txt -o LICENSE
shasum -a 256 LICENSE
```

Expected: `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30  LICENSE`. If the digest differs, stop and ask the owner: Task 1.6 pins this digest.

**Step 3: Write the interpreter pin, the ignore rules and the project file**

Create `.python-version` with:

```text
3.12
```

Create `.gitignore` with:

```text
# Python and tool caches
__pycache__/
*.py[cod]
.venv/
.pytest_cache/
.ruff_cache/
build/
dist/
*.egg-info/

# Lab data and scratch: never committed (design 4.6; sandbox/ is NOT EVIDENCE)
artifacts/
datasets/
sandbox/

# Local environment and OS files
.env
.DS_Store
MUJOCO_LOG.TXT
```

Create `pyproject.toml` with:

```toml
[project]
name = "kedalion-lab"
version = "0.1.0"
description = "Personal bimanual SO-ARM101 imitation-learning lab with gated, hash-chained evidence"
license = "Apache-2.0"
requires-python = ">=3.12,<3.13"
dependencies = [
    "mujoco==3.17.0",
    "numpy>=2.0,<2.3",
    "pydantic>=2",
    "PyYAML",
]

[project.optional-dependencies]
robot = ["lerobot[feetech,core_scripts]==0.6.1"]
train = ["lerobot[feetech,core_scripts,training]==0.6.1"]

[dependency-groups]
dev = ["pytest>=9.2", "ruff==0.17.3"]

[project.scripts]
kedalion = "kedalion.cli:main"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/kedalion"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = ["--strict-markers", "--import-mode=importlib"]
markers = [
    "hardware: needs the powered rig and a named supervising human; never runs in CI",
    "mps: needs Apple MPS",
    "slow: takes longer than about a minute",
]

[tool.ruff]
line-length = 100

[tool.ruff.lint]
select = ["B", "E", "F", "I", "UP", "W"]
```

Notes: the `[tool.hatch.build.targets.wheel]` table is required (facts-sim-env.md section 0 item 12); `--import-mode=importlib` lets two groups use the same test file name in different folders; `--strict-markers` turns a misspelt `hardware` marker into an error instead of a test that silently runs in CI.

**Step 4: Create the empty package and the failing test**

```bash
mkdir -p src/kedalion tests/unit
: > src/kedalion/__init__.py
```

Create `tests/unit/test_version.py` with:

```python
from importlib.metadata import version

import kedalion


def test_package_version_matches_distribution_metadata() -> None:
    assert kedalion.__version__ == "0.1.0"
    assert version("kedalion-lab") == kedalion.__version__
```

**Step 5: Lock and install the core and dev environment**

```bash
uv venv --python 3.12
uv lock
uv sync
uv pip list | grep -i -E "^(torch|lerobot|opencv-python-headless|pyserial) "
```

Expected: `Using CPython 3.12.12`, `Resolved 123 packages`, `Installed 22 packages` (counts from 2026-11-04), and no output from the last command: the core and dev environment holds no torch, lerobot, opencv or pyserial.

**Step 6: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_version.py::test_package_version_matches_distribution_metadata -v`

Expected: FAIL with `AttributeError: module 'kedalion' has no attribute '__version__'`.

**Step 7: Write the minimal implementation**

Replace the contents of `src/kedalion/__init__.py` with:

```python
"""Kedalion: a personal, supervised bimanual SO-ARM101 imitation-learning lab."""

__version__ = "0.1.0"
```

**Step 8: Run the test to verify it passes, then lint**

Run: `uv run pytest tests/unit/test_version.py::test_package_version_matches_distribution_metadata -v`

Expected: `PASSED`, `1 passed`.

Run: `uv run ruff check`

Expected: `All checks passed!`

Run: `uv run ruff format --check`

Expected: `2 files already formatted`

**Step 9: Commit**

```bash
git add LICENSE .gitignore .python-version pyproject.toml uv.lock src/kedalion/__init__.py tests/unit/test_version.py
git commit -m "chore: bootstrap kedalion-lab package under Apache-2.0"
```

---

### Task 1.2: The `kedalion` command and its subcommand registrars

**Files:**
- Create: `src/kedalion/cli.py`, `tests/unit/test_cli.py`

**Step 1: Write the failing test**

Create `tests/unit/test_cli.py` with:

```python
import sys
import types

import pytest

from kedalion import __version__, cli


def test_version_flag_prints_version_and_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"kedalion {__version__}"


def test_no_subcommand_prints_usage_and_returns_2(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main([]) == 2
    assert capsys.readouterr().out.startswith("usage: kedalion")


def test_registrar_entry_adds_subcommand_whose_handler_sets_exit_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def register(subparsers) -> None:
        parser = subparsers.add_parser("echo-code", help="test-only subcommand")
        parser.add_argument("code", type=int)
        parser.set_defaults(func=lambda args: args.code)

    module = types.ModuleType("kedalion_test_registrar")
    module.register = register
    monkeypatch.setitem(sys.modules, "kedalion_test_registrar", module)
    monkeypatch.setattr(cli, "REGISTRARS", ("kedalion_test_registrar:register",))
    assert cli.main(["echo-code", "7"]) == 7
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_cli.py -v`

Expected: collection ERROR with `ImportError: cannot import name 'cli' from 'kedalion'`.

**Step 3: Write the minimal implementation**

Create `src/kedalion/cli.py` with:

```python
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

REGISTRARS: tuple[str, ...] = ()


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
```

**Step 4: Run the tests and the console script**

Run: `uv run pytest tests/unit/test_cli.py -v`

Expected: `3 passed`.

Run: `uv run kedalion --version`

Expected: `kedalion 0.1.0`.

Run: `uv run kedalion; echo "exit=$?"`

Expected: the usage text starting `usage: kedalion [-h] [--version] <command> ...`, then `exit=2`.

**Step 5: Lint and commit**

```bash
uv run ruff check
uv run ruff format --check
git add src/kedalion/cli.py tests/unit/test_cli.py
git commit -m "feat(cli): add kedalion entry point with subcommand registrars"
```

Expected from ruff: `All checks passed!` and `4 files already formatted`

---

### Task 1.3: Public-text rules (claim words, local paths, private names)

These rules implement plan hard rules 1-2 and design H-10 and section 7 for every file of a repository that goes public with its whole history. Three design choices to know before reading the code:
- Each claim pattern starts with `\b` directly before its word, and the path patterns bracket one letter, so the module's own source never matches itself.
- A banned claim word is exempt inside a fenced code block of a Markdown file and on any line that carries `claims-policy:allow`. An unclosed fence is reported, so a missing closing fence cannot silently exempt the rest of a file. Local paths and private names have no exemption.
- The private names that design section 7 removes are stored as SHA-256 digests of their lowercase spelling, so neither this plan nor the repository spells them. A short name's digest only confirms a guess; this is a leak check, not secrecy.

**Files:**
- Create: `src/kedalion/public_text.py`, `tests/unit/test_public_text.py`

**Step 1: Write the failing test**

Create `tests/unit/test_public_text.py` with:

```python
import hashlib

import pytest

from kedalion import public_text as pt

FENCE = "`" * 3
WORD = "safe"  # claims-policy:allow


@pytest.mark.parametrize(
    "line",
    [
        "The arm is safe.",  # claims-policy:allow
        "It stops safely.",  # claims-policy:allow
        "a fail-safe relay",  # claims-policy:allow
        "a SECURE link",  # claims-policy:allow
        "results are guaranteed",  # claims-policy:allow
        "certified by a lab",  # claims-policy:allow
        "a certificate of origin",  # claims-policy:allow
        "no conformity assessment",  # claims-policy:allow
        "production-ready code",  # claims-policy:allow
        "production grade",  # claims-policy:allow
        "early traction",  # claims-policy:allow
        "customer-owned evidence",  # claims-policy:allow
        "a Physical AI lab",  # claims-policy:allow
        "the PhysicalAI folder",  # claims-policy:allow
    ],
)
def test_claim_rules_flag_each_banned_word(line: str) -> None:
    assert pt.claim_violations(line, markdown=False) != []


@pytest.mark.parametrize(
    "line",
    [
        "Safety State Machine",
        "data = yaml.safe_load(stream)",
        "security review",
        "feature extraction",
        "soft real-time loop",
        "a physical air gap",
    ],
)
def test_claim_rules_ignore_near_misses(line: str) -> None:
    assert pt.claim_violations(line, markdown=False) == []


def test_markdown_fenced_code_is_exempt_and_prose_is_not() -> None:
    text = "\n".join(["intro", FENCE + "python", f"x = '{WORD}'", FENCE, f"a {WORD} arm"])
    hits = pt.claim_violations(text, markdown=True)
    assert [(h.line, h.kind, h.detail) for h in hits] == [(5, "claim", WORD)]


def test_fence_closes_only_with_same_char_and_at_least_opening_length() -> None:
    lines = [FENCE + "`", FENCE, f"{WORD} inside", "~~~~", FENCE + "`", f"{WORD} outside"]
    hits = pt.claim_violations("\n".join(lines), markdown=True)
    assert [h.line for h in hits] == [6]


def test_tilde_and_indented_fences_are_recognised() -> None:
    lines = ["~~~", WORD, "~~~", "1. step", "   " + FENCE + "sh", f"   echo {WORD}", "   " + FENCE]
    assert pt.claim_violations("\n".join(lines), markdown=True) == []


def test_unclosed_fence_is_reported_instead_of_exempting_the_rest() -> None:
    hits = pt.claim_violations("\n".join(["ok", FENCE, WORD]), markdown=True)
    assert [(h.line, h.kind) for h in hits] == [(2, "fence")]


def test_fences_do_not_exempt_non_markdown_text() -> None:
    text = "\n".join([FENCE, WORD, FENCE])
    assert [h.line for h in pt.claim_violations(text, markdown=False)] == [2]


def test_allow_marker_exempts_only_its_own_line() -> None:
    text = f"{WORD} <!-- {pt.ALLOW_MARKER} -->\n{WORD}"
    assert [h.line for h in pt.claim_violations(text, markdown=True)] == [2]


@pytest.mark.parametrize(
    "text",
    [
        "/" + "Users/alice/project",
        "/" + "home/bob/project",
        "see /" + "private/tmp/scratch",
        "/" + "private/var/folders/x",
        "/" + "var/folders/ab/T/x",
        "cd /" + "tmp/work",
        "/" + "Volumes/LabSSD/datasets",
        "~" + "/Documents/GitHub",
        "C:" + "\\Users\\alice",
    ],
)
def test_local_path_rules_flag_user_and_scratch_paths(text: str) -> None:
    assert pt.local_path_violations(text) != []


@pytest.mark.parametrize(
    "text",
    [
        "tests/unit/test_cli.py",
        "https://example.com/home/page",
        "/dev/cu.usbmodem1101",
        "/sbin/sha256sum -c SHA256SUMS",
        "~" + "/.cache/huggingface/lerobot",
        "<PYTHON_ENV>/lib/python3.14/site-packages",
        "../Kedalion-evidence-archive/",
    ],
)
def test_local_path_rules_ignore_relative_device_and_generic_paths(text: str) -> None:
    assert pt.local_path_violations(text) == []


def test_private_term_rule_matches_hashed_terms_without_spelling_them() -> None:
    digest = hashlib.sha256(b"zebra-quartz").hexdigest()
    hits = pt.private_term_violations("ok\nsee Zebra-Quartz's notes", digests=frozenset({digest}))
    expected = [(2, "private-name", f"sha256:{digest[:12]}")]
    assert [(h.line, h.kind, h.detail) for h in hits] == expected


def test_private_term_rule_checks_parts_of_hyphenated_tokens() -> None:
    digest = hashlib.sha256(b"zebra").hexdigest()
    assert pt.private_term_violations("zebra-quartz-notes", digests=frozenset({digest})) != []


def test_shipped_private_term_digests_are_six_sha256_hex_strings() -> None:
    assert len(pt.PRIVATE_TERM_SHA256) == 6
    assert all(len(d) == 64 and set(d) <= set("0123456789abcdef") for d in pt.PRIVATE_TERM_SHA256)
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_public_text.py -v`

Expected: collection ERROR with `ImportError: cannot import name 'public_text' from 'kedalion'`.

**Step 3: Write the implementation**

Create `src/kedalion/public_text.py` with:

```python
"""Public-text rules: banned claim words, local paths and private names (stdlib only).

Every tracked text file is public once the repository is. A banned claim word may appear
only inside a fenced code block of a Markdown file or on a line that carries ALLOW_MARKER
(verbatim quotes, policy text, self-tests). Local paths and private names have no exemption.
"""

from __future__ import annotations

import hashlib
import re
from typing import NamedTuple

ALLOW_MARKER = "claims-policy:allow"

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
```

**Step 4: Confirm the six digests against design section 7**

Open the unredacted design (`../manipulation-lab-proposal-2026-11-03/2026-11-03-manipulation-lab-design.md`), section 7, the paragraph that starts "After approval". It lists six names in parentheses after "private repositories, folders and documents". Type them, lowercase, hyphens and underscores kept, in place of `NAME1 ... NAME6` (the names stay out of this plan on purpose):

```bash
python3 -I -c 'import hashlib, sys; print("\n".join(sorted(hashlib.sha256(a.lower().encode()).hexdigest() for a in sys.argv[1:])))' NAME1 NAME2 NAME3 NAME4 NAME5 NAME6
```

Expected: exactly the six digests of `PRIVATE_TERM_SHA256`, in the same (sorted) order. Do not save this command line in any file or shell history that enters the repository.

**Step 5: Run the test to verify it passes, then lint**

Run: `uv run pytest tests/unit/test_public_text.py -v`

Expected: `45 passed`.

Run: `uv run ruff check`

Expected: `All checks passed!`

Run: `uv run ruff format --check`

Expected: `6 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/public_text.py tests/unit/test_public_text.py
git commit -m "feat(boundary): add public-text rules for claim words, local paths and private names"
```

---

### Task 1.4: Scan the working tree and the history; the repository boundary test

`scan_repo` reads every tracked file plus every untracked file that `.gitignore` does not exclude, so a violation fails the test before it is staged. Binary files (a NUL byte or invalid UTF-8) are skipped, because vendored meshes and images contain byte pairs that look like a home-relative path (computed: 12 of the 26 Menagerie `robotstudio_so101` files at commit 3abca2e3 do). `uv.lock` is exempt from the claim rules only, because a dependency's package name contains a banned stem. `scan_history` reads every blob reachable from any ref, because the D-03 flip publishes the whole history.

**Files:**
- Modify: `src/kedalion/public_text.py`
- Create: `tests/unit/test_public_text_scan.py`, `tests/boundary/test_repo_public_text.py`

**Step 1: Write the failing tests**

```bash
mkdir -p tests/boundary
```

Create `tests/unit/test_public_text_scan.py` with:

```python
import subprocess
from pathlib import Path

import pytest

from kedalion import public_text as pt

WORD = "safe"  # claims-policy:allow
USER_PATH = "/" + "Users/alice"


def git(root: Path, *args: str) -> None:
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(
        ["git", *identity, "-c", "commit.gpgsign=false", *args],
        cwd=root,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-b", "main")
    (tmp_path / ".gitignore").write_text("ignored/\n")
    return tmp_path


def test_scan_repo_reports_untracked_files_and_skips_ignored_ones(repo: Path) -> None:
    (repo / "notes.md").write_text(f"intro\na {WORD} arm\n")
    (repo / "ignored").mkdir()
    (repo / "ignored" / "x.md").write_text(f"{WORD}\n")
    assert pt.scan_repo(repo) == [f"notes.md:2: claim: {WORD}"]


def test_scan_repo_reports_local_path_with_file_and_line(repo: Path) -> None:
    (repo / "run.sh").write_text(f"echo ok\ncd {USER_PATH}\n")
    assert pt.scan_repo(repo) == [f"run.sh:2: local-path: {USER_PATH}"]


def test_scan_repo_skips_binary_files_and_exempts_uv_lock_from_claims(repo: Path) -> None:
    (repo / "mesh.stl").write_bytes(b"\x00\x01" + USER_PATH.encode())
    (repo / "uv.lock").write_text('name = "certifi"\n')  # claims-policy:allow
    assert pt.scan_repo(repo) == []


def test_scan_history_finds_a_violation_removed_from_the_working_tree(repo: Path) -> None:
    (repo / "notes.md").write_text(f"{WORD}\n")
    git(repo, "add", "notes.md")
    git(repo, "commit", "-m", "add")
    git(repo, "rm", "-q", "notes.md")
    git(repo, "commit", "-m", "remove")
    assert pt.scan_repo(repo) == []
    problems = pt.scan_history(repo)
    assert len(problems) == 1
    assert problems[0].endswith(f" notes.md:1: claim: {WORD}")


def test_main_prints_problems_and_returns_1(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "notes.md").write_text(f"{WORD}\n")
    assert pt.main(["--root", str(repo)]) == 1
    assert capsys.readouterr().out.splitlines() == [
        f"notes.md:1: claim: {WORD}",
        "public text: 1 problem(s)",
    ]


def test_main_returns_0_on_a_clean_tree(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert pt.main(["--root", str(repo)]) == 0
    assert capsys.readouterr().out.splitlines() == ["public text: 0 problem(s)"]
```

Create `tests/boundary/test_repo_public_text.py` with:

```python
"""Every tracked or committable text file is public text (design H-10, section 7)."""

from pathlib import Path

from kedalion.public_text import scan_repo

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_repository_text_has_no_banned_claim_local_path_or_private_name() -> None:
    assert scan_repo(REPO_ROOT) == []
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/unit/test_public_text_scan.py -v`

Expected: `6 failed`: four with `AttributeError: module 'kedalion.public_text' has no attribute 'scan_repo'` and two with `... has no attribute 'main'`.

Run: `uv run pytest tests/boundary/test_repo_public_text.py -v`

Expected: collection ERROR with `ImportError: cannot import name 'scan_repo' from 'kedalion.public_text'`.

**Step 3: Write the implementation**

In `src/kedalion/public_text.py`, replace:

```python
import hashlib
import re
from typing import NamedTuple

ALLOW_MARKER = "claims-policy:allow"
```

with:

```python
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
```

Append to `src/kedalion/public_text.py`:

```python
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
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/unit/test_public_text_scan.py tests/boundary/test_repo_public_text.py -v`

Expected: `7 passed`.

**Step 5: Prove the boundary test fails on a planted violation**

```bash
mkdir -p docs
printf 'This arm is %s.\n' safe > docs/claims-probe.md
uv run pytest tests/boundary/test_repo_public_text.py -v
```

Expected: FAIL, with this line in the assertion message:

```text
E         Left contains one more item: 'docs/claims-probe.md:1: claim: safe'
```

```bash
rm docs/claims-probe.md
rmdir docs
uv run pytest tests/boundary/test_repo_public_text.py -v
uv run python -m kedalion.public_text
```

Expected: `1 passed`, then `public text: 0 problem(s)`.

**Step 6: Lint and commit**

```bash
uv run ruff check
uv run ruff format --check
git add src/kedalion/public_text.py tests/unit/test_public_text_scan.py tests/boundary/test_repo_public_text.py
git commit -m "test(boundary): scan working tree and history for public-text violations"
```

Expected from ruff: `All checks passed!` and `8 files already formatted`

---

### Task 1.5: The core never imports lerobot, serial or cv2

Core is every module under `src/kedalion/` except the adapter packages `src/kedalion/hardware/` and `src/kedalion/lerobot_adapters/` (plan hard rule 4). Two complementary checks: an AST scan that also sees imports inside functions, and a subprocess that installs an import blocker, imports every core module and runs `kedalion --help` (which imports every registrar, adapters included), so a transitive import fails too. Two self-tests plant violations and require each detector to fire.

**Files:**
- Create: `tests/boundary/test_core_imports.py`

**Step 1: Write the test**

Create `tests/boundary/test_core_imports.py` with:

```python
"""The core never imports lerobot, serial or cv2 (plan hard rule 4).

Core is every module under src/kedalion except the adapter packages kedalion.hardware and
kedalion.lerobot_adapters. The AST scan sees function-local imports; the subprocess with an
import blocker sees transitive imports, including what `kedalion --help` loads.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import textwrap
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_DIR = REPO_ROOT / "src" / "kedalion"
FORBIDDEN = ("lerobot", "serial", "cv2")
ADAPTER_PACKAGES = ("hardware", "lerobot_adapters")

BLOCKER = textwrap.dedent(
    """
    import importlib, importlib.abc, json, sys

    forbidden, modules, cli_module, extra_path = json.loads(sys.argv[1])
    if extra_path:
        sys.path.insert(0, extra_path)

    class Blocker(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if any(fullname == f or fullname.startswith(f + ".") for f in forbidden):
                raise RuntimeError("forbidden import: " + fullname)
            return None

    sys.meta_path.insert(0, Blocker())
    for name in modules:
        importlib.import_module(name)
    if cli_module:
        try:
            importlib.import_module(cli_module).main(["--help"])
        except SystemExit as exc:
            assert exc.code == 0, exc.code
    print("imported", len(modules), "modules")
    """
)


def core_files(package_dir: Path) -> list[Path]:
    return sorted(
        path
        for path in package_dir.rglob("*.py")
        if path.relative_to(package_dir).parts[0] not in ADAPTER_PACKAGES
    )


def module_name(package_dir: Path, path: Path) -> str:
    parts = [package_dir.name, *path.relative_to(package_dir).with_suffix("").parts]
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def forbidden_imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.append(node.module)
    return [n for n in names if any(n == f or n.startswith(f + ".") for f in FORBIDDEN)]


def run_blocker(
    modules: list[str], cli_module: str | None, extra_path: str = ""
) -> subprocess.CompletedProcess[str]:
    payload = json.dumps([list(FORBIDDEN), modules, cli_module, extra_path])
    return subprocess.run(
        [sys.executable, "-I", "-c", BLOCKER, payload], capture_output=True, text=True
    )


def test_core_source_has_no_forbidden_import_statement() -> None:
    violations = [
        f"{path.relative_to(REPO_ROOT)} -> {name}"
        for path in core_files(PACKAGE_DIR)
        for name in forbidden_imports(path)
    ]
    assert violations == []


def test_importing_every_core_module_and_cli_help_loads_no_forbidden_module() -> None:
    modules = [module_name(PACKAGE_DIR, path) for path in core_files(PACKAGE_DIR)]
    result = run_blocker(modules, "kedalion.cli")
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-1] == f"imported {len(modules)} modules"


def test_ast_scan_flags_planted_function_local_and_from_imports(tmp_path: Path) -> None:
    planted = tmp_path / "planted.py"
    planted.write_text(
        "import serializer\n"
        "from cv2 import imread\n"
        "def connect():\n"
        "    import serial.tools.list_ports\n"
        "    from lerobot.robots import so_follower\n"
    )
    assert forbidden_imports(planted) == ["cv2", "serial.tools.list_ports", "lerobot.robots"]


def test_blocker_flags_planted_transitive_import(tmp_path: Path) -> None:
    package = tmp_path / "plantedpkg"
    package.mkdir()
    (package / "__init__.py").write_text("from plantedpkg import camera\n")
    (package / "camera.py").write_text("import cv2\n")
    result = run_blocker(["plantedpkg"], None, extra_path=str(tmp_path))
    assert result.returncode != 0
    assert "forbidden import: cv2" in result.stderr
```

**Step 2: Run it**

Run: `uv run pytest tests/boundary/test_core_imports.py -v`

Expected: `4 passed` (the two planted-violation self-tests prove both detectors fire).

**Step 3: Prove the test fails on a planted core import**

```bash
printf 'import serial\n' > src/kedalion/_probe.py
uv run pytest tests/boundary/test_core_imports.py -v
```

Expected: `2 failed, 2 passed`; the AST test reports `src/kedalion/_probe.py -> serial` and the blocker test reports `RuntimeError: forbidden import: serial`.

```bash
rm src/kedalion/_probe.py
uv run pytest tests/boundary/test_core_imports.py -v
```

Expected: `4 passed`.

**Step 4: Lint and commit**

Run: `uv run ruff check`

Expected: `All checks passed!`

Run: `uv run ruff format --check`

Expected: `9 files already formatted`

```bash
git add tests/boundary/test_core_imports.py
git commit -m "test(boundary): core never imports lerobot, serial or cv2"
```

---

### Task 1.6: README lines 1-2, NOTICE and AGENTS.md

README line 1 is the claim and the gloss (the gloss verbatim from the Master PRD prompt v1.1, D-01); line 2 is the evidence-ladder rung and the date (design 4.6, D-03). Line 1 ends with a backslash, a Markdown hard line break, so the two lines render as two lines. Write the date of the day you commit in ISO form; the test checks the format, not the value.

**Files:**
- Create: `tests/boundary/test_repo_surface.py`, `README.md`, `NOTICE`, `AGENTS.md`

**Step 1: Write the failing test**

Create `tests/boundary/test_repo_surface.py` with:

```python
"""Repository surface required before the public flip (design 4.6 and D-03)."""

import hashlib
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# https://www.apache.org/licenses/LICENSE-2.0.txt, 11358 bytes (SHA-256 computed 2026-11-04).
APACHE_2_0_SHA256 = "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
GLOSS = (
    "Kedalion, the forge-hand Hephaestus lent to the blinded Orion; Kedalion rode on the "
    "giant's shoulders and guided him toward the sunrise: a sighted guide steering a strong "
    "body that cannot see."
)
RUNG_LINE = re.compile(
    r"Evidence-ladder rung: sim-only; no powered hardware run yet \(\d{4}-\d{2}-\d{2}\)\."
)


def read(name: str) -> str:
    return (REPO_ROOT / name).read_text(encoding="utf-8")


def test_license_is_the_unmodified_apache_2_0_text() -> None:
    digest = hashlib.sha256((REPO_ROOT / "LICENSE").read_bytes()).hexdigest()
    assert digest == APACHE_2_0_SHA256


def test_readme_line_1_is_claim_and_gloss_and_line_2_is_rung_and_date() -> None:
    line_1, line_2 = read("README.md").splitlines()[:2]
    assert line_1.startswith("Kedalion is ")
    assert line_1.endswith(GLOSS + "\\")
    assert RUNG_LINE.fullmatch(line_2)


def test_notice_names_every_attribution() -> None:
    notice = read("NOTICE")
    for name in ("LeRobot", "MuJoCo Menagerie", "SO-ARM100", "Hermes", "Universal Manipulation"):
        assert name in notice


def test_agents_md_carries_hard_stops_and_permission_rules() -> None:
    agents = read("AGENTS.md")
    for required in (
        "(S2)",
        "(S4)",
        "(S11)",
        "never `git add -A`",
        "no language model in the control loop",
        "NOT EVIDENCE",
        "claims-policy:allow",
    ):
        assert required in agents
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/boundary/test_repo_surface.py -v`

Expected: `3 failed, 1 passed`; the three failures are `FileNotFoundError` for `README.md`, `NOTICE` and `AGENTS.md`; the LICENSE test passes.

**Step 3: Write the three files**

Create `README.md` with:

````markdown
Kedalion is a personal lab for bimanual imitation learning on two SO-ARM101 leader-follower pairs, where every result must pass a gate and carry a hash-chained evidence bundle. Kedalion, the forge-hand Hephaestus lent to the blinded Orion; Kedalion rode on the giant's shoulders and guided him toward the sunrise: a sighted guide steering a strong body that cannot see.\
Evidence-ladder rung: sim-only; no powered hardware run yet (2026-11-04).

**Model proposes. Environment verifies. Gate decides. Trace proves. Capability is not permission.**

## Scope

Personal lab, supervised, tabletop only, deployment permission NONE; every result is bounded to this rig and this protocol. The lab studies leader-follower teleoperation with action chunking (ALOHA/ACT lineage) and, in a later phase, UMI-style handheld capture.

The evidence ladder has four rungs: sim-only; sim + domain randomization; sim validated against real data; hardware-validated (lab, supervised). Line 2 names a higher rung only after that rung's gate has passed.

## Trust state carried by every evidence bundle

| Dimension | Values |
|---|---|
| gate_verdict | PROVEN / NOT_PROVEN / CONDITIONAL / INVALID_EVIDENCE |
| evidence_integrity | INTERNALLY_CONSISTENT / INVALID_EVIDENCE / UNVERIFIED |
| authenticity | NOT_AUTHENTICATED |
| authorization | NOT_ISSUED / HW_SESSION (issued by a human for one session; never derived from a verdict) |
| deployment_permission | NONE |
| scope | SIMULATION_ONLY / HW_LAB_SUPERVISED |
| authoritative_status | NOT_DEFINED |

## What is not claimed

- No powered hardware run has produced evidence in this repository yet.
- Nothing here is a safety claim; each safeguard is as good as the test it passed on the day.
- Bundles are tamper-evident by local SHA-256 chaining, not independently authenticated.
- No simulation number enters an evaluation table; simulation results are labeled sim-only.
- Every success rate carries its denominator k/n, its condition and its interval.
- The name is not unique: a GitHub search on 2026-11-03 found small repositories named kedalion, including robotic-control projects.

## Working on it

```sh
uv sync
uv run pytest -m "not hardware and not mps and not slow"
uv run ruff check
uv run ruff format --check
```

`AGENTS.md` lists the rules for every contributor. The approved design is `docs/plans/2026-11-03-manipulation-lab-design.md`; decisions are in `docs/decisions/`.
````

Create `NOTICE` with:

```text
Kedalion
Copyright 2026 the Kedalion authors

Licensed under the Apache License, Version 2.0 (see LICENSE).

This repository depends on, vendors or adapts the works below. Each keeps the license its
upstream publishes (design proposal v0.2, section 4.2; Master PRD prompt v1.1, Licensing).

- LeRobot (Hugging Face), Apache-2.0: optional dependency through the "robot" and "train"
  extras.
- MuJoCo (Google DeepMind), Apache-2.0: simulation dependency.
- MuJoCo Menagerie model robotstudio_so101 (Google DeepMind), Apache-2.0: vendored with its
  own LICENSE under third_party/menagerie/robotstudio_so101/ by the simulation tasks.
- SO-ARM100 and SO-ARM101 (TheRobotStudio), Apache-2.0: the arm design the lab builds on.
- Hermes (github.com/bohueilin/Hermes), Apache-2.0: evidence rules adapted by specification,
  listed in docs/contracts/CONTRACT_PARITY.md.
- Universal Manipulation Interface (Chi et al. 2024), MIT: the Phase-2 capture method; no UMI
  code is included.
```

Create `AGENTS.md` with:

```markdown
# Agent instructions for this repository

This repository is public. Kedalion is a personal, supervised, tabletop lab for bimanual
imitation learning on SO-ARM101 arms; README line 2 states its current evidence-ladder rung.

- Permission: never push, open or edit a pull request, merge, upload, publish or change
  repository visibility without the owner's own message naming the exact branch and commit.
- Staging: stage named paths only, never `git add -A`. Private material never enters this
  repository, and committed files carry no local paths (`tests/boundary/` fails otherwise).
- Record only checks you ran, with their output. Never raise a byte bound or pin.
- Hardware boundary: software talks only to the serial devices listed in
  `configs/robots/ports.yaml`, bound by USB serial number; no network control path;
  no language model in the control loop.
- Hard stops: no powered run without the Week-0 e-stop evidence file and a passing per-session
  e-stop test (S2), the exclusion zone in place (S4), a named supervising human holding the
  e-stop (S11), and a register read-back that matches `configs/safety/registers.yaml`.
  A plan step that moves hardware says so in bold and lists these preconditions.
- Rates: no success rate without its denominator k/n, its condition and its interval.
- Claims: the banned claim words in `src/kedalion/public_text.py` never appear in public text
  outside fenced code or a line carrying the `claims-policy:allow` marker. Write "soft
  real-time" for this loop; label simulation results sim-only.
- Protected paths: `pyproject.toml`, `uv.lock`, `.github/`, `tests/boundary/`,
  `src/kedalion/public_text.py`, `configs/safety/` and `third_party/` change only through an
  owner-approved, reviewed change.
- `sandbox/` is gitignored and NOT EVIDENCE.
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/boundary -v`

Expected: `9 passed`.

**Step 5: Commit**

```bash
git add README.md NOTICE AGENTS.md tests/boundary/test_repo_surface.py
git commit -m "docs: add README claim and rung lines, NOTICE and AGENTS.md"
```

---

### Task 1.7: CI workflow and the hardware marker

CI runs on Ubuntu and macOS with Python 3.12 (design 4.6), installs core + dev only (no torch), runs `ruff check` and `ruff format --check`, and deselects `hardware`, `mps` and `slow` tests (plan hard rule 4). Actions are pinned to full commit SHAs because setup-uv has no floating major tag since v8 (doc-stated, facts-sim-env.md section 2.4, setup-uv v8.0.0 release notes).

**Files:**
- Create: `tests/boundary/test_ci_and_markers.py`, `.github/workflows/ci.yml`

**Step 1: Write the failing test**

Create `tests/boundary/test_ci_and_markers.py` with:

```python
"""CI installs core + dev only and never runs hardware tests (plan hard rule 4, design 4.6)."""

import ast
import re
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
SELECTION = '-m "not hardware and not mps and not slow"'


def jobs() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]


def steps() -> list[dict]:
    return [step for job in jobs().values() for step in job["steps"]]


def test_ci_matrix_covers_ubuntu_and_macos() -> None:
    assert jobs()["test"]["strategy"]["matrix"]["os"] == ["ubuntu-latest", "macos-latest"]


def test_every_action_is_pinned_to_a_full_commit_sha() -> None:
    uses = [step["uses"] for step in steps() if "uses" in step]
    assert uses
    assert all(re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", u) for u in uses)


def test_ci_installs_core_and_dev_only_and_deselects_hardware_tests() -> None:
    runs = [step["run"] for step in steps() if "run" in step]
    assert "uv sync --locked" in runs
    assert {"uv run --locked ruff check", "uv run --locked ruff format --check"} <= set(runs)
    assert not any("--extra" in run or "--all-extras" in run for run in runs)
    assert any(run.startswith("uv run --locked pytest") and SELECTION in run for run in runs)


def test_markers_are_registered(pytestconfig: pytest.Config) -> None:
    names = {line.split(":", 1)[0] for line in pytestconfig.getini("markers")}
    assert {"hardware", "mps", "slow"} <= names


def hardware_marked(path: Path) -> bool:
    """True if the module sets pytestmark to include pytest.mark.hardware, or every test is
    decorated with it."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in tree.body:
        targets = getattr(node, "targets", [])
        if any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in targets):
            if "pytest.mark.hardware" in ast.unparse(node.value):
                return True
    tests = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith("test")
    ]
    return bool(tests) and all(
        "pytest.mark.hardware" in [ast.unparse(d) for d in test.decorator_list] for test in tests
    )


def test_every_module_under_tests_hardware_carries_the_hardware_marker() -> None:
    unmarked = [
        str(path.relative_to(REPO_ROOT))
        for path in sorted((REPO_ROOT / "tests" / "hardware").rglob("test_*.py"))
        if not hardware_marked(path)
    ]
    assert unmarked == []


def test_marker_check_flags_a_planted_unmarked_test(tmp_path: Path) -> None:
    planted = tmp_path / "test_planted.py"
    marked = "@pytest.mark.hardware\ndef test_a():\n    pass\n"
    unmarked = "def test_b():\n    pass\n"
    planted.write_text("import pytest\n" + marked + unmarked)
    assert not hardware_marked(planted)
    planted.write_text("import pytest\npytestmark = pytest.mark.hardware\n" + unmarked)
    assert hardware_marked(planted)
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/boundary/test_ci_and_markers.py -v`

Expected: `3 failed, 3 passed`; the three failures are `FileNotFoundError` for `.github/workflows/ci.yml`.

**Step 3: Write the workflow**

If Task 1.1 Step 1 printed a uv version other than 0.9.26, put that version in the `version:` line, so CI resolves with the uv that wrote `uv.lock`.

```bash
mkdir -p .github/workflows
```

Create `.github/workflows/ci.yml` with:

```yaml
name: ci

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  test:
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, macos-latest]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - uses: astral-sh/setup-uv@68559e99cc807c1eb7e9238fd43a15bba460eec2 # v10.3.3
        with:
          version: "0.9.26" # the uv that wrote uv.lock
          python-version: "3.12"
      - run: uv sync --locked
      - run: uv run --locked ruff check
      - run: uv run --locked ruff format --check
      - run: uv run --locked pytest -m "not hardware and not mps and not slow"
```

**Step 4: Run the tests, then the CI commands locally**

Run: `uv run pytest tests/boundary/test_ci_and_markers.py -v`

Expected: `6 passed`.

Run:

```bash
uv sync --locked
uv run --locked ruff check
uv run --locked ruff format --check
uv run --locked pytest -m "not hardware and not mps and not slow"
```

Expected: `Resolved 123 packages` and `Audited 22 packages`, then `All checks passed!`, then `13 files already formatted`, then `70 passed`.

**Step 5: Commit**

```bash
git add .github/workflows/ci.yml tests/boundary/test_ci_and_markers.py
git commit -m "ci: run ruff and non-hardware tests on Ubuntu and macOS"
```

---

### Task 1.8: ADR-0001 placement, ADR-0002 name, ADR-0003 contracts

**Files:**
- Create: `tests/boundary/test_decisions.py`, `docs/decisions/ADR-0001-placement.md`, `docs/decisions/ADR-0002-name.md`, `docs/decisions/ADR-0003-contracts.md`

**Step 1: Write the failing test**

Create `tests/boundary/test_decisions.py` with:

```python
"""The three foundation decisions are recorded as accepted ADRs (design 4.6)."""

import re
from pathlib import Path

import pytest

DECISIONS = Path(__file__).resolve().parents[2] / "docs" / "decisions"


@pytest.mark.parametrize(
    "name", ["ADR-0001-placement.md", "ADR-0002-name.md", "ADR-0003-contracts.md"]
)
def test_adr_is_accepted_and_dated(name: str) -> None:
    lines = (DECISIONS / name).read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith(f"# {name[:8]}: ")
    assert "Status: accepted" in lines
    assert any(re.fullmatch(r"Date: \d{4}-\d{2}-\d{2}", line) for line in lines)
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/boundary/test_decisions.py -v`

Expected: `3 failed`, each `FileNotFoundError` for one ADR file.

**Step 3: Write the three ADRs**

```bash
mkdir -p docs/decisions
```

Create `docs/decisions/ADR-0001-placement.md` with:

```markdown
# ADR-0001: Placement in a new, independent repository

Status: accepted
Date: 2026-11-04
Decision: D-10 of design proposal v0.2, approved by the owner with all recommended defaults.

## Context

The lab needs Python `>=3.12,<3.13` for LeRobot 0.6.1, its own Apache-2.0 license, hardware
rules for a supervised bench and its own CI. The candidate homes were: (A) a new repository
inside the umbrella folder chosen in D-10; (B) the same repository at the top level of the
owner's checkout folder; (C) inside Hermes; (D) inside Hephaestus; (E) inside a private
repository or the Origin website monorepo; (F) one monorepo over the umbrella folder.

## Decision

Option A: the new, independent repository `bohueilin/Kedalion`, created private and made
public at the first commit that carries README lines 1-2, the LICENSE and green CI (D-03).

## Reasons (design sections 4.2 and 4.3)

- Hermes' public identity is one sentence, "simulation-only" (its GitHub description and
  README line 4); the first servo write here would make it false. Its interpreter range
  `>=3.11,<3.12` also cannot install LeRobot, which needs `>=3.12`.
- Hephaestus pins `>=3.14,<3.15` and `torch==2.13.0`, has no LICENSE file and is a frozen
  torch.compile lab.
- A private repository cannot carry public evidence, and the Origin monorepo is a website
  whose published history is immutable.
- One git root cannot be public and private at once (F).

## Consequences

- Nothing is imported from Hermes, Hephaestus or Origin; shared rules are copied by
  specification with golden vectors (ADR-0003).
- Committed files carry no local paths, and the umbrella folder's name is never a public
  self-description; `tests/boundary/` enforces both.
- The decision is revisited under the conditions listed in design section 4.4, for example
  if the lab must hold private material.
```

Create `docs/decisions/ADR-0002-name.md` with:

```markdown
# ADR-0002: The name Kedalion

Status: accepted
Date: 2026-11-04
Decision: D-01 of design proposal v0.2, approved by the owner with all recommended defaults.

## Decision

Repository `bohueilin/Kedalion`, distribution `kedalion-lab`, package and CLI `kedalion`.
The gloss goes on every surface: "Kedalion, the forge-hand Hephaestus lent to the blinded
Orion; Kedalion rode on the giant's shoulders and guided him toward the sunrise: a sighted
guide steering a strong body that cannot see."

## Reasons

- A sighted guide steering a strong body that cannot see is a visuomotor policy on a servo
  arm, and the portfolio invariant in one image. The name ties to Hephaestus by relation
  without reusing a name the portfolio already uses twice.
- On 2026-11-03 the repository name and the PyPI names `kedalion` and `kedalion-lab` were
  free (design section 4.5, doc-stated).

## Costs and collisions (design section 4.5, searches of 2026-11-03)

- Obscurity, so the gloss is mandatory; autocorrect to "cedalion"; the K spelling is
  deliberate (Greek Κηδαλίων, Latin Cedalion).
- A GitHub search found 11 repositories named kedalion, all with 0 stars; two are
  robotic-control repositories and one pairs Kedalion with Hephaestus. PyPI `cedalion` is an
  fNIRS framework. This repository never claims that the name is unique.
- Runner-up Daedalus collides with a funded manufacturing-robotics company in the same hiring
  market; Chiron was rejected for three namesakes inside dexterous manipulation.

## Consequences

Rename only before the first tagged release, while no evidence digest binds the name.
```

Create `docs/decisions/ADR-0003-contracts.md` with:

```markdown
# ADR-0003: Shared contracts are copied by specification, never imported

Status: accepted
Date: 2026-11-04
Decision: design proposal v0.2 section 4.8 and D-12, approved by the owner with all
recommended defaults.

## Decision

Kedalion never imports `hermes.*`, `hephaestus.*` or anything from Origin. Each rule it
shares with them is re-implemented here, recorded in `docs/contracts/CONTRACT_PARITY.md` with
source repository, file and commit, and locked by golden vectors in `tests/contract/`.

Pinned sources: Hermes@5c44823 (commit 5c448232014f289d5f4cd3162c0581c0a2262616,
Apache-2.0) and Hephaestus@73b3111 (commit 73b31110c00bd5f8325dc0f000b2734507401920, no
license file).

## D-12: canonical JSON

Kedalion uses the Hermes variant: `sort_keys`, separators `(",", ":")`, `allow_nan=False`,
`ensure_ascii=False`, UTF-8, `-0.0` normalized to `0.0`, non-string keys rejected. Hephaestus
uses `ensure_ascii=True` and keeps `-0.0`; the two agree byte for byte on ASCII-only,
`-0.0`-free, string-keyed input. Golden vectors from both are vendored with their source
commit. The bundle domain string is `kedalion.bundle.v1`.

## Licensing of copied material

- Hermes is Apache-2.0; copied rules and vectors are attributed in NOTICE.
- Hephaestus has no license file. Its archived fixture bundle enters `tests/fixtures/` only
  after the owner, who owns both repositories, confirms in writing that the fixture may be
  redistributed here under Apache-2.0. The commit that adds the fixture quotes that
  confirmation, with its date, in this ADR.

## Consequences

- Departures from the sources (trust-state scope `HW_LAB_SUPERVISED`, authorization
  `NOT_ISSUED` or `HW_SESSION`, the extra `gate_verdict` and `evidence_integrity`
  dimensions) are listed as non-parity items in `CONTRACT_PARITY.md`.
- The scheduled parity workflow of design section 4.3 (amendment 2) is not part of the
  foundation plan; until it exists, parity is re-checked by hand at every source pin change.
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/boundary -v`

Expected: `18 passed`.

Run: `uv run python -m kedalion.public_text`

Expected: `public text: 0 problem(s)`.

**Step 5: Commit**

```bash
git add docs/decisions/ADR-0001-placement.md docs/decisions/ADR-0002-name.md docs/decisions/ADR-0003-contracts.md tests/boundary/test_decisions.py
git commit -m "docs(decisions): record ADR-0001 placement, ADR-0002 name, ADR-0003 contracts"
```

---

### Task 1.9: The redacted public copy of the design

Design section 7: the copy uses repository-relative names in place of local paths and the umbrella folder's name, drops the measured workstation state (keeping the Week-0 storage and backup requirements), drops agent and session references, and drops every detail about private repositories, folders and documents; it is committed only after `tests/boundary/` passes on it, and redacted before its first commit, because the repository goes public with its full history (D-03). The unredacted original never enters the working tree: a script in the gitignored `sandbox/` reads it from the proposal folder and writes only the redacted copy. The script checks the source digest (its edits are keyed to line numbers of that exact file) and the output digest.

What the script changes, by line of the original (645 lines):

| Original lines | Change | Rule (design section 7) |
|---|---|---|
| 1 | inserts, after the title, a blank line and a note: what was redacted, the approval, and that the appendix, the Master PRD prompt and `evaluation/` are not published | context for readers of the copy |
| 23, 33, 34, 78, 408 | "this folder", "this Mac mini", "this machine" become the unpublished proposal folder and the lab's Mac mini | repository-relative names |
| 35, 37, 497, 601, 618 | the agent-brief row, the agent count and transcripts clause, and the references to the drafting process's coordinator are removed or reworded | agent and session references |
| 66, 141, 205 | the measured disk, backup and installed-interpreter state is replaced by the requirement it implied (free space and a backup destination before recording; uv-managed CPython 3.12) | measured workstation state |
| 450, 452, 453, 458, 483 | deleted: the private repository's row, the umbrella folder's contents row, the workstation row, the note on the umbrella's contents, and the workspace option that depends on private folders | private details; workstation state |
| 54, 162, 441, 449, 464, 465, 468, 469, 475, 484, 485, 502, 541, 550, 576, 620 | the umbrella folder's name, the home-relative paths and the names of private repositories become "the umbrella folder", repository-relative paths or "a private repository" | local paths; private details |
| 544, 546 | section 4.7 (the umbrella folder's index file) is reduced to a one-line note | private details |
| 616 | the parenthesised list of private names is removed; the allowlist sentence names the F27, H-2, H-8 and H-10 lines; "stay in this non-git folder" becomes "stay outside the repository" | private details; records the allowlist actually used |
| 115, 594, 600, 602 | the marker `<!-- claims-policy:allow -->` is appended (F27 quotes the v1.0 wording defect; H-2, H-8 and H-10 are the honesty-policy lines) | the only allowlisted lines |

**Files:**
- Create: `tests/boundary/test_design_copy.py`, `docs/plans/2026-11-03-manipulation-lab-design.md` (written by the script)
- Scratch, never committed: `sandbox/redact_design.py`

**Step 1: Write the failing test**

Create `tests/boundary/test_design_copy.py` with:

```python
"""The public design copy obeys the redaction rules of design section 7."""

from pathlib import Path

from kedalion.public_text import ALLOW_MARKER

DESIGN = (
    Path(__file__).resolve().parents[2] / "docs" / "plans" / "2026-11-03-manipulation-lab-design.md"
)
NOTE = "> Public copy of design proposal v0.2, redacted under the rules of its section 7"
# Only the quote of the v1.0 wording defect (F27) and the honesty-policy lines H-2, H-8 and
# H-10 may carry the allow marker.
MARKED_LINE_PREFIXES = ("| F27 |", "- H-2 ", "- H-8 ", "- H-10 ")
# Measured workstation state and agent or session references, which section 7 drops.
DROPPED = (
    "diskutil",
    "tmutil",
    "GB free",
    "Time Machine",
    "hermes-dev",
    "this machine",
    "this Mac mini",
    "orchestrator",
    "transcript",
    "every agent",
    "one agent",
)


def test_copy_keeps_the_title_and_opens_with_the_redaction_note() -> None:
    lines = DESIGN.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "# Bimanual manipulation learning lab — design proposal v0.2"
    assert lines[2].startswith(NOTE)


def test_only_the_v1_defect_quote_and_honesty_policy_lines_carry_the_marker() -> None:
    lines = DESIGN.read_text(encoding="utf-8").splitlines()
    marked = [line for line in lines if ALLOW_MARKER in line]
    assert len(marked) == len(MARKED_LINE_PREFIXES)
    assert all(line.startswith(MARKED_LINE_PREFIXES) for line in marked)


def test_workstation_state_and_agent_references_are_dropped() -> None:
    text = DESIGN.read_text(encoding="utf-8")
    assert [token for token in DROPPED if token in text] == []
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/boundary/test_design_copy.py -v`

Expected: `3 failed`, each `FileNotFoundError` for `docs/plans/2026-11-03-manipulation-lab-design.md`.

**Step 3: Check the source digest**

Run: `shasum -a 256 ../manipulation-lab-proposal-2026-11-03/2026-11-03-manipulation-lab-design.md`

Expected: `1c2544699bff822102d22d4603185eb36b9ec74fb3b2e6b1d9a3c0fc0440a0ad`. If it differs, stop and ask the owner: the design changed after approval, and the script's line numbers no longer apply.

**Step 4: Write the redaction script**

```bash
mkdir -p sandbox docs/plans
git check-ignore sandbox/redact_design.py
```

Expected: `sandbox/redact_design.py` (the path is ignored, so the script can never be staged).

Create `sandbox/redact_design.py` with:

```python
"""Write the redacted public copy of design proposal v0.2 (rules of design section 7).

Usage, from the repository root:
    uv run python sandbox/redact_design.py <unredacted design> docs/plans/2026-11-03-manipulation-lab-design.md
Lives in sandbox/ (gitignored) and is never committed.
"""

import hashlib
import sys
from pathlib import Path

SOURCE_SHA256 = "1c2544699bff822102d22d4603185eb36b9ec74fb3b2e6b1d9a3c0fc0440a0ad"
OUTPUT_SHA256 = "e0efb7bd4e717d7acb17f046390bbac98305c64a4b87b5d2afc07cb353a994fb"
MARKER = " <!-- claims-policy:allow -->"
# F27 quotes the v1.0 wording defect; H-2, H-8 and H-10 are the honesty-policy lines.
MARK = [115, 594, 600, 602]
# Rows and paragraphs about the agent brief, a private repository, the umbrella folder's
# contents, the measured workstation and the private-folder workspace option.
DELETE = [35, 450, 452, 453, 458, 483]
NOTE = (
    "> Public copy of design proposal v0.2, redacted under the rules of its section 7 before "
    "its first commit: repository-relative names replace local paths and the umbrella folder "
    "name, and measured workstation state, agent and session references and details of "
    "private repositories, folders and documents are removed. The owner approved this "
    "proposal with all recommended defaults on 2026-11-04. The companion technical appendix, "
    "the Master PRD prompt and the `evaluation/` folder are not published in this repository; "
    'citations such as "Table 6", "1.26", "S11" or "F27" refer to them.'
)
REPLACE = {
    23: "Companion files in the unpublished proposal folder (not in this repository):",
    33: "| `evaluation/dossiers/` | research dossiers R1–R7 and gap-1..4 (primary sources, with read-only measurements on the lab's Mac mini) |",
    34: "| `evaluation/calc/` | the scripts behind every `computed` label (`python3 -I`, run on the lab's Mac mini) |",
    37: "How the evaluation was produced (so its weight can be judged): seven research dossiers from primary sources plus read-only measurements on the owner's Mac mini; five independent critique lenses (systems and real-time, imitation learning, functional safety, product and portfolio, evidence and statistics) producing 75 raw findings, merged to 40; 36 of them adversarially verified by paired skeptics, all 36 CONFIRMED, two downgraded from P0 to P1 (F02, F06) and one from P1 to P2 (F32); 4 low-severity findings carried without verification; placement judged by three independent judges and then attacked by a refuter; a completeness critic found 12 gaps, four of which were researched. claims the panel could not source are listed under `unsourced_claims` in `evaluation/gaps-and-strengths.json`. Proposal v0.1 was then reviewed by three further critics (technical fidelity, honesty rails and writing, decision quality), whose serious issues were each checked by a skeptic against the same sources; this v0.2 applies them. The pre-panel drafts are kept in the unpublished `evaluation/` folder for comparison; where the panel's sourced work contradicted them (the name, on the refuter's collision research), the panel's work wins.",
    54: "**Placement: a new, independent repository under the umbrella folder (option A), unanimous across three judges, not refuted.** Hermes cannot host it: its public identity is one falsifiable sentence, \"simulation-only\" (GitHub description, README line 4), which the first servo write would make false, and that, not the interpreter pin, is the decisive blocker. Its own interpreter range `>=3.11,<3.12` cannot install LeRobot `>=3.12`, and `src/hermes`, `pyproject.toml` and `.github` are test-protected; a separate pyproject and CI job under `Hermes/labs/` (C-prime, 4.3) would get around the pin and the protected package paths, which is why the identity sentence decides. Hephaestus cannot host it (`>=3.14,<3.15` and `torch==2.13.0` pins, no LICENSE file, a frozen torch.compile lab whose codename is already shared with a private repository). the owner's private repositories have a no-crossing rule; Origin is the website monorepo; a monorepo of the umbrella folder would fuse public, private and non-redistributable material. Recommended identity (the refuter's name, not a judge majority: the judges' first choices were Chiron twice and Daedalus once, and Kedalion was the third-listed candidate of two judges; 4.5): repository **Kedalion** (`bohueilin/Kedalion`, distribution `kedalion-lab`, package and CLI `kedalion`), Python `>=3.12,<3.13`, Apache-2.0, created private and flipped public at the first commit that carries the honest README line, the LICENSE and green CI. Runner-up name: Daedalus. Chiron is rejected for this lab specifically (three namesakes inside dexterous manipulation).",
    66: "**Week-0 storage and backup requirements, independent of any design choice:** the lab workstation needs free space and a backup destination before any data is recorded. A Python 3.12 environment with torch is several GB (`experience`; measure after `uv sync`). One ACT checkpoint is ≈207 MB of weights and ≈3× that with optimizer state, so a 20k–50k-step run saved every 5,000 steps writes ≈2.5–6.2 GB (`computed`: 0.62 GB × 4–10); a Diffusion checkpoint is ≈1.05 GB of weights. The 300-episode data ladder is ≈622 GB uncompressed at 25 s per episode, or ≈836 GB at Table 7e's 33.6 s mean towel episode (3 cameras × 30 fps × 921,600 B per 640×480 frame, `computed`; compressed size unmeasured). Owner decision D-18: free ≥ ~100 GB or add an external SSD on the second front port's SuperSpeed link, choose a backup target, fix the video codec before episode one (LeRobot persists the first episode's encoder settings), and snapshot each data-ladder rung as an immutable copy before the next rung is appended.",
    78: "- USB root-hub isolation is a real macOS concern and the lab's Mac mini has four independent xHCI controllers to exploit (Table 1.26, measured with `ioreg`).",
    141: "| 1 | Workstation storage and backup: free space and a backup destination are required before recording; `--resume` mutates the shards earlier checkpoints were trained on | D-18: free ≥ 100 GB or external SSD; backup target; immutable snapshot per data-ladder rung; codec frozen before episode one; measure bytes per episode at the chosen codec in Week 0 |",
    162: "| Trust layer | Origin | receipts, attestations, verifier surface | evidence formats, never robot code |",
    205: "| Python | `>=3.12,<3.13`; uv-managed CPython 3.12 | same |",
    408: "| ACT training, 50 episodes, 3 × 480p, batch 8 | Mac mini M4 Pro, MPS, fp32 | 4.2–12.7 h for 5–10 epochs (30k–45k frames); 1–2 days per 100k steps (`computed` lower bound from a synthetic step measured on the lab's Mac mini, 0.811 s/step; real-dataloader multiplier 1.0–1.5× `experience`); the prompt's 720p overhead camera doubles it |",
    441: "Where does the lab live: (A) a new repository inside the umbrella folder, with its own public GitHub repository; (B) a new repository at the top level of the owner's checkout folder; (C) inside Hermes (`src/hermes/manipulation` or `Hermes/labs/`); (D) inside Hephaestus; (E) inside a private repository or Origin; (F) converting the umbrella folder into one monorepo.",
    449: '| Hephaestus | `requires-python >=3.14,<3.15`, `torch==2.13.0`; no LICENSE file and GitHub license `null`; last push 2026-09-06; scope string frozen to "Machine-local CPU evidence; laptop thermal state may affect timings."; declared complete by the owner on 2026-09-04; its codename is also used by a private repository |',
    464: "| **A** new repo inside the umbrella folder | 9 / 9 / 9 | the only shape that satisfies all five boundaries at once: own interpreter, own license, own hardware rules without falsifying Hermes' identity sentence, own CI and release cadence (the FleetLab extraction criterion holds from day one), public visibility without touching the private split; follows the owner's own taxonomy and the sibling evidence-archive pattern |",
    465: "| B same repo at the top level | 7 / 8 / 8 | identical on GitHub; avoids the umbrella folder's label in any visible path (judge 2); loses the owner's local grouping beside Hephaestus, its evidence archive and the other sibling folders; collapses into A with one symlink |",
    468: "| E a private repository or Origin | 1 / 1 / 2 | private with a no-crossing rule, or the website's build input under immutable-main rules; evidence should flow to Origin as receipts, not code |",
    469: "| F monorepo of the umbrella folder | 1 / 0 / 0 | one git root cannot be public and private at once; it leaks private history or hides the public labs, and breaks Origin's rulesets and the separation of non-redistributable data |",
    475: "- The lab must hold private material (NDA, customer data): decide before the first commit; material may move only from public to private, never the reverse.",
    484: "- Demo videos, screenshots or pasted tool output will routinely show the checkout path (H-8 treats the umbrella folder's name as a local label only, and the no-local-paths boundary test covers committed files only): prefer B plus a symlink from the umbrella folder to `../Kedalion`, which is A for every tool that follows the link and changes nothing on GitHub.",
    485: "- Anyone proposes `git init` at the umbrella folder or a workspace file spanning siblings: that is option F; refuse.",
    497: "Also rejected: Talos (PAL Robotics humanoid; PyPI taken), Dactyl (OpenAI in-hand manipulation), Prometheus, Argus, Ergane (collides with a private repository's namesake), Hephaestus (used twice already). Name provenance: the panel did not converge on a name, and no judge scored names numerically. The consolidation and boundaries judges recommended Chiron (both had found the ANR-DFG-JST CHIRON dual-arm project and rated the collision risk MEDIUM), each with Kedalion/Cedalion as their third choice; judge 1 rated Kedalion low on collisions but high on legibility cost and warned that a Hephaestus attendant re-attaches the lab to the twice-used Hephaestus name. The legibility judge recommended Daedalus, as did the pre-panel draft. The refuter rejected Chiron on its three namesakes inside dexterous manipulation and recommended Kedalion. This proposal follows the refuter's final position, not the judges' majority; choosing Chiron at D-01 means siding with the judges and accepting those collisions.",
    502: "Kedalion/          git → github.com/bohueilin/Kedalion (Apache-2.0; private until the first honest commit, then public)",
    541: "../Kedalion-evidence-archive/   non-git sibling in the umbrella folder: sealed bundles, datasets, videos; composite digests recorded in the repo",
    544: "### 4.7 Umbrella folder index (dropped from the public copy)",
    546: "This section described a non-git index file for the local umbrella folder. It is not part of this repository and is dropped from the public copy.",
    550: "The lab never imports `hermes.*`, `hephaestus.*` or anything from Origin or a private repository (interpreters are disjoint by construction; Origin's evidence core is JavaScript). Each copied rule is recorded with source repository, file and commit in `docs/contracts/CONTRACT_PARITY.md`, locked by golden vectors in `tests/contract/`, and re-checked by the scheduled parity workflow:",
    576: "| D-10 | Placement | option A, new repo inside the umbrella folder | B | everything in section 4 |",
    601: "- H-9 The pre-panel judgments (name, several numbers) were superseded by the panel's sourced work wherever they disagreed; the panel's method is described in section 0 so its weight can be judged, and its outputs are preserved in the unpublished `evaluation/` folder for audit.",
    616: "After approval: a redacted copy of this document moves to `<Name>/docs/plans/2026-11-03-manipulation-lab-design.md` once the repository exists. The copy uses repository-relative names in place of local paths and the umbrella folder name, drops the measured workstation state (keeping the Week-0 storage and backup requirements), drops session and agent references, and drops every detail about private repositories, folders and documents. It is committed only after `tests/boundary/` exists and passes on it, with only the line that quotes the v1.0 wording defect and the honesty-policy lines H-2, H-8 and H-10 allowlisted, and before its first commit rather than at the public flip, because the repository goes public with its full history (D-03). The unredacted original, the appendix and `evaluation/` stay outside the repository. Then the implementation plan is written next (brainstorming → writing-plans), covering repository creation, the Week-0 gate, and the Block-1 bring-up in that order; nothing is ordered or powered before the Week-0 gate items exist in the repository as checklists with evidence files.",
    618: "Status of the revised Master PRD prompt v1.1: it was drafted once; three auditors checked coverage of F01–F40 and the 12 gaps, the wording rails, and usability; a reviser applied their issues; a final check against the technical appendix found no rail violations and no local paths. The remaining partial items (augmentation ranges, spares, the optional fourth camera, the policy-class FMEA row, one license line, the MI300X option) and the numbers still lacking a label were then closed by hand. It is meant to be run together with the technical appendix (both unpublished), after the owner's section-5 answers replace its defaults.",
    620: "What was deliberately not done in this pass: no repository or scaffold; no umbrella index file; no change to Hermes, Hephaestus, Origin or any private repository; no hardware orders; no removal or move of anything in the umbrella folder.",
}


def main(source: str, target: str) -> int:
    data = Path(source).read_bytes()
    if hashlib.sha256(data).hexdigest() != SOURCE_SHA256:
        print("source is not design proposal v0.2 as approved; stop and ask the owner")
        return 1
    lines: list[str] = []
    for number, line in enumerate(data.decode("utf-8").split("\n"), start=1):
        if number in DELETE:
            continue
        line = REPLACE.get(number, line) + (MARKER if number in MARK else "")
        lines += [line, "", NOTE] if number == 1 else [line]
    result = "\n".join(lines).encode("utf-8")
    Path(target).write_bytes(result)
    digest = hashlib.sha256(result).hexdigest()
    print(f"{target} sha256 {digest}")
    return 0 if digest == OUTPUT_SHA256 else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
```

**Step 5: Run the script**

Run: `uv run python sandbox/redact_design.py ../manipulation-lab-proposal-2026-11-03/2026-11-03-manipulation-lab-design.md docs/plans/2026-11-03-manipulation-lab-design.md; echo "exit=$?"`

Expected: `docs/plans/2026-11-03-manipulation-lab-design.md sha256 e0efb7bd4e717d7acb17f046390bbac98305c64a4b87b5d2afc07cb353a994fb`, then `exit=0`. A non-zero exit means the source or the script differs from this plan; do not commit.

**Step 6: Run the boundary tests and review the change set**

Run: `uv run pytest tests/boundary -v`

Expected: `21 passed`.

Run: `uv run python -m kedalion.public_text`

Expected: `public text: 0 problem(s)`.

Run: `git diff --no-index --stat ../manipulation-lab-proposal-2026-11-03/2026-11-03-manipulation-lab-design.md docs/plans/2026-11-03-manipulation-lab-design.md`

Expected: `1 file changed, 37 insertions(+), 41 deletions(-)`. Read the full diff once (drop `--stat`, add `--word-diff`) and confirm every change is one the table above lists.

Run: `git status --short`

Expected: exactly `?? docs/plans/` and `?? tests/boundary/test_design_copy.py` (nothing from `sandbox/`).

**Step 7: Commit**

```bash
git add docs/plans/2026-11-03-manipulation-lab-design.md tests/boundary/test_design_copy.py
git commit -m "docs(plans): add the redacted public copy of design proposal v0.2"
```

---

### Task 1.10: Copy this plan into `docs/plans/`

The plan is published as one index file and seven part files, one per group (G1 to G7). The index holds only prose, the dependency list between the groups and links to the parts.

**Files:**
- Create: `docs/plans/2026-11-04-kedalion-plan-index.md`, `docs/plans/2026-11-04-kedalion-plan-G1.md`, `docs/plans/2026-11-04-kedalion-plan-G2.md`, `docs/plans/2026-11-04-kedalion-plan-G3.md`, `docs/plans/2026-11-04-kedalion-plan-G4.md`, `docs/plans/2026-11-04-kedalion-plan-G5.md`, `docs/plans/2026-11-04-kedalion-plan-G6.md`, `docs/plans/2026-11-04-kedalion-plan-G7.md`

**Step 1: Copy the plan**

The eight files sit next to the design in the proposal folder (the repository's sibling folder in the umbrella) under these names.

```bash
for part in index G1 G2 G3 G4 G5 G6 G7; do cp "../manipulation-lab-proposal-2026-11-03/2026-11-04-kedalion-plan-$part.md" "docs/plans/2026-11-04-kedalion-plan-$part.md"; done
ls docs/plans
```

Expected: `2026-11-03-manipulation-lab-design.md`, then the eight files `2026-11-04-kedalion-plan-G1.md` to `2026-11-04-kedalion-plan-G7.md` and `2026-11-04-kedalion-plan-index.md`.

**Step 2: Run the boundary tests on it**

Run: `uv run pytest tests/boundary -v`

Expected: `21 passed`.

Run: `uv run python -m kedalion.public_text`

Expected: `public text: 0 problem(s)`. If a line of the plan is reported, reword it in both copies and re-run. Never add the allow marker to plan prose: it is reserved for verbatim quotes and policy lines.

**Step 3: Commit**

```bash
git add docs/plans/2026-11-04-kedalion-plan-index.md docs/plans/2026-11-04-kedalion-plan-G1.md docs/plans/2026-11-04-kedalion-plan-G2.md docs/plans/2026-11-04-kedalion-plan-G3.md docs/plans/2026-11-04-kedalion-plan-G4.md docs/plans/2026-11-04-kedalion-plan-G5.md docs/plans/2026-11-04-kedalion-plan-G6.md docs/plans/2026-11-04-kedalion-plan-G7.md
git commit -m "docs(plans): add the foundation implementation plan (index and seven parts)"
```

---

### Task 1.11: Create the private GitHub repository and push

Two outward-facing actions, each behind its own STOP gate. Run them one at a time; never batch them with each other or with any other step.

**Files:** none (remote state only).

**Step 1: Read-only checks**

```bash
git status --short
uv run python -m kedalion.public_text --history
gh auth status
gh repo view bohueilin/Kedalion --json name 2>&1 | head -n 1
```

Expected: no output from `git status --short`; `public text: 0 problem(s)` (every commit is clean, since the flip in Task 1.13 publishes all of them); `gh auth status` shows the owner's account logged in with token scopes including `repo` and `workflow` (`workflow` is needed to push `.github/workflows/`); `gh repo view` fails with a "Could not resolve to a Repository" message (the name is still free; unverified wording).

**Step 2: STOP: requires the owner's explicit go-ahead in chat. Create the private repository.**

```bash
gh repo create bohueilin/Kedalion --private --source . --remote origin --description "Personal bimanual SO-ARM101 imitation-learning lab with gated, hash-chained evidence; sim-only, no powered hardware run yet"
```

**Step 3: Read-only check of the new repository**

```bash
gh repo view bohueilin/Kedalion --json visibility --jq .visibility
git remote -v
git rev-parse HEAD
```

Expected: `PRIVATE`; `origin` pointing at `https://github.com/bohueilin/Kedalion.git` for fetch and push; the commit SHA to name when asking for the push.

**Step 4: STOP: requires the owner's explicit go-ahead in chat, naming branch `main` and the commit printed in Step 3. Push.**

```bash
git push -u origin main
```

Expected: `branch 'main' set up to track 'origin/main'.`

---

### Task 1.12: Confirm CI is green on the pushed commit

Read-only.

**Files:** none.

**Step 1: Watch the run for HEAD**

```bash
RUN_ID="$(gh run list --workflow ci.yml --commit "$(git rev-parse HEAD)" --limit 1 --json databaseId --jq '.[0].databaseId')"
gh run watch "$RUN_ID" --exit-status
gh run view "$RUN_ID" --json conclusion,jobs --jq '.conclusion, (.jobs[] | "\(.name) \(.conclusion)")'
```

Expected: `success`, then `test (ubuntu-latest) success` and `test (macos-latest) success`. This settles two unverified items: setup-uv installs uv 0.9.26 on both runners, and the 70-plus non-hardware tests pass on Linux.

**Step 2: If a job fails**

Run `gh run view "$RUN_ID" --log-failed`, reproduce the failure locally as a failing test, fix it with the usual TDD steps and a named-path commit, and push again only after a new explicit go-ahead (Task 1.11 Step 4). Do not continue to Task 1.13 until Step 1 prints `success` for the HEAD commit.

---

### Task 1.13: D-03 visibility flip

D-03: public at the first commit carrying README lines 1-2, the LICENSE and green CI. The whole history becomes public, so the history scan runs again immediately before the flip.

**Files:** none (remote state only).

**Step 1: Read-only preconditions**

```bash
git status --short
git fetch origin
git rev-parse HEAD origin/main
uv run pytest tests/boundary/test_repo_surface.py -v
uv run python -m kedalion.public_text --history
gh run list --workflow ci.yml --commit "$(git rev-parse HEAD)" --limit 1 --json conclusion --jq '.[0].conclusion'
```

Expected: no output from `git status --short`; the two SHAs printed by `git rev-parse` are equal (what was checked is what GitHub holds); `4 passed` (README lines 1-2, LICENSE, NOTICE, AGENTS.md); `public text: 0 problem(s)`; `success`.

**Step 2: STOP: requires the owner's explicit go-ahead in chat, naming the commit printed in Step 1. Make the repository public.**

```bash
gh repo edit bohueilin/Kedalion --visibility public --accept-visibility-change-consequences
```

**Step 3: Read-only check of the public surface**

```bash
gh repo view bohueilin/Kedalion --json visibility,description,licenseInfo --jq '.visibility, .description, .licenseInfo.spdxId'
```

Expected: `PUBLIC`, the description set in Task 1.11 Step 2, then `Apache-2.0` (GitHub's license detection on the unmodified LICENSE text; unverified until run).
