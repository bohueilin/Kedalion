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
