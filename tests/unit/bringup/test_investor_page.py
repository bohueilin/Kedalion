"""The investor page keeps its counts, its limits and its links to published sources."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
PROTOCOLS = ROOT / "docs/protocols"


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    directory = tmp_path_factory.mktemp("exhibit")
    command = [sys.executable, str(ROOT / "tools/build_website_prototype.py")]
    subprocess.run([*command, "--exhibit-dir", str(directory)], check=True)
    return (directory / "investors.html").read_text()


def figure(page, label):
    svg = re.search(rf'<svg[^>]*aria-label="{re.escape(label)}">.*?</svg>', page)[0]
    return svg.count('class="on"'), len(re.findall(r'class="(?:on|off|same)"', svg))


def test_every_figure_draws_the_count_beside_it(page):
    for label, lit, total in (
        ("48 trials, 2 filled", 2, 48),
        ("48 trials, none filled", 0, 48),
        ("12 policies, all 12 filled", 12, 12),
        ("128 cards, all accepted", 128, 128),
        ("128 cards, none accepted", 0, 128),
        ("25 cases, all noticed at once", 25, 25),
        ("25 cases, none noticed", 0, 25),
        ("16 cases, 8 filled", 8, 16),
        ("80 attempts, 4 filled", 4, 80),
        ("175 cases: 50 reacted one step earlier, 125 were unchanged", 50, 175),
    ):
        assert figure(page, label) == (lit, total), label


def test_counts_follow_the_published_studies(page):
    reach = (PROTOCOLS / "arm-reach-study.md").read_text()
    assert "8 of 16 cases passed the grip check" in reach
    assert "Of 80 route attempts, four produced complete" in reach
    assert "replayed three under the per-case limit and confirmed none" in reach
    assert "80 attempts gave 4 complete candidates. Three were replayed and none" in page
    ball = (PROTOCOLS / "continuous-sphere-catch.md").read_text()
    assert "Object-centered optical diagnostic, native samples, keyed target reaction | 48" in ball
    assert "In 2 of 48 trials it found all four." in page
    codec = (PROTOCOLS / "codec-card-results.md").read_text()
    assert "| Clean | 128 | 0 |" in codec


def test_limits_stay_on_the_page(page):
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", page))
    for limit in (
        "Simulation only. No arm has been powered.",
        "It is not a result.",
        "The counts don’t say how often this would happen on a real bench.",
        "No grasp was tested.",
        "It all ran on software stand-ins, and the raw records are private.",
        "That doesn’t show that no route exists.",
        "no session has been authorized",
        "Neither study is approved yet.",
        "Nothing here is permission to deploy.",
    ):
        assert limit in text, limit


def test_page_loads_nothing_from_other_sites(page):
    assert "default-src 'none'" in page
    loaded = re.findall(r'<(?:script|img)[^>]*src="([^"]+)"|<link[^>]*href="([^"]+)"', page)
    assert loaded and not [a or b for a, b in loaded if "//" in (a or b)]


def test_repository_links_point_at_files_that_exist(page):
    paths = re.findall(r"/blob/trace-20261216-local/([^\"#]+)", page)
    assert paths and all((ROOT / path).is_file() for path in paths)
