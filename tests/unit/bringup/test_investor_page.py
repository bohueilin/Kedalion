"""The investor page keeps its counts and its limits."""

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
    return svg.count('class="on"'), len(re.findall(r'class="(?:on|off)"', svg))


def test_every_figure_draws_the_count_beside_it(page):
    for label, lit, total in (
        ("48 trials, 2 went wrong", 2, 48),
        ("48 trials, 0 filled", 0, 48),
        ("12 models, 12 went wrong", 12, 12),
        ("128 cards, 128 filled", 128, 128),
        ("128 cards, 0 filled", 0, 128),
        ("25 cases, 25 filled", 25, 25),
        ("25 cases, 0 filled", 0, 25),
        ("175 cases, 50 changed", 50, 175),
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
    assert "In 2 of 48 trials the ball fooled it completely</h2>" in page
    codec = (PROTOCOLS / "codec-card-results.md").read_text()
    assert "| Clean | 128 | 0 |" in codec


def test_limits_stay_on_the_page(page):
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", page))
    for limit in (
        "No physical result. No arm has been powered.",
        "works on the check. Simulation only so far.",
        "this page will keep saying “simulation only”.",
        "The time limit, the grading instructions and who grades still have to be settled.",
        "It is not a result.",
        "The counts don’t say how often this would happen on a real bench.",
        "No force was tested.",
        "No grasp was tested.",
        "It all ran on software stand-ins, and the raw records are private.",
        "A route may still exist.",
        "Neither has been approved or run.",
        "Nothing here is permission to deploy.",
    ):
        assert limit in text, limit


def test_the_line_that_a_reader_finishes_comes_last(page):
    lines = re.findall(r'<button type="button" aria-pressed="false">(.*?)</button>', page)
    assert [line.endswith("…") for line in lines] == [False, False, False, True]
