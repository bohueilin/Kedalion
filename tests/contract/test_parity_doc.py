"""CONTRACT_PARITY.md and trust-boundary.md stay bound to the code and the vectors."""

import re
from pathlib import Path

from kedalion.evidence.bundle import BUNDLE_DOMAIN, INTEGRITY_LIMITATION
from kedalion.evidence.scope import EVIDENCE_BOUNDARY

REPO = Path(__file__).resolve().parents[2]
PARITY = (REPO / "docs" / "contracts" / "CONTRACT_PARITY.md").read_text(encoding="utf-8")
BOUNDARY = (REPO / "docs" / "trust-boundary.md").read_text(encoding="utf-8")
VECTOR_ID = re.compile(r"\b(?:CJ|TR|SH|KB)-\d+\b")
VECTOR_FILES = [
    "tests/contract/test_canonical_vectors.py",
    "tests/contract/test_hephaestus_fixture.py",
    "tests/contract/test_verifier_parity.py",
    "tests/unit/test_bundle_write.py",
    "tests/unit/test_trace.py",
]


def test_every_vector_used_in_the_vector_files_is_documented():
    used = set()
    for name in VECTOR_FILES:
        used |= set(VECTOR_ID.findall((REPO / name).read_text(encoding="utf-8")))
    assert len(used) >= 16, sorted(used)
    assert sorted(used - set(VECTOR_ID.findall(PARITY))) == []


def test_parity_file_names_both_source_commits_and_the_domain():
    assert "5c448232014f289d5f4cd3162c0581c0a2262616" in PARITY
    assert "73b31110c00bd5f8325dc0f000b2734507401920" in PARITY
    assert BUNDLE_DOMAIN in PARITY


def test_docs_quote_the_constants_verbatim():
    assert INTEGRITY_LIMITATION in PARITY
    assert INTEGRITY_LIMITATION in BOUNDARY
    assert EVIDENCE_BOUNDARY in BOUNDARY
