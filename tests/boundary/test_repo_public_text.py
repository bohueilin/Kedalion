"""Every tracked or committable text file is public text (design H-10, section 7)."""

from pathlib import Path

from kedalion.public_text import scan_repo

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_repository_text_has_no_banned_claim_local_path_or_private_name() -> None:
    assert scan_repo(REPO_ROOT) == []
