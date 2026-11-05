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
