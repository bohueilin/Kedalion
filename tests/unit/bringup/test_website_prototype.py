"""Check the public offline page, its source bindings and its no-script representation."""

import hashlib
import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SITE = ROOT / "docs/design/prototype"
BUILD = ROOT / "tools/build_website_prototype.py"


class Structure(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.words = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.words.append(data)


def test_digest_bound_static_page_from_current_inputs(tmp_path):
    out = tmp_path / "index.html"
    subprocess.run([sys.executable, str(BUILD), "--output", str(out)], check=True)
    page = out.read_text()
    assert out.read_bytes() == (SITE / "index.html").read_bytes()
    data = re.search(r'<script id="study-data" type="application/json">(.+?)</script>', page, re.S)[
        1
    ]
    assert data.encode() == (SITE / "study.json").read_bytes()
    receipt = json.loads((SITE.parent / "figures/codec-card-example.json").read_text())
    for key in ("png_sha256", "mobile_png_sha256"):
        assert receipt[key] in page
    for digest in [
        hashlib.sha256(data.encode()).hexdigest(),
        json.loads(data)["cohorts"]["A"]["source_sha256"],
    ]:
        assert digest in page


def test_static_fallback_and_scopes_are_complete():
    page = (SITE / "index.html").read_text()
    structure = Structure()
    structure.feed(page)
    ids = [attrs["id"] for _, attrs in structure.tags if "id" in attrs]
    assert len(set(ids)) == len(ids)
    assert {"lab", "replay", "questions", "trace", "readiness", "tick-table", "slot"} <= set(ids)
    panels = re.findall(r'<article class="coverage-panel">(.+?)</article>', page, re.S)
    assert len(panels) == 2 and panels[0] == panels[1]
    for metric in ("512 / 512", "0 / 128", "32 / 32", "0 / 32", "19.57", "5.95", "6.18"):
        assert metric in panels[0]
    for expected in (
        "Planned — no bench result",
        "No physical result recorded",
        "Design schematic",
        "No arrow: Gate 2 does not authorize HW_SESSION",
        "Read selected tick",
        "78.59",
        "Trace unavailable",
        "Missing observation",
        "Pixel",
        "Proposed",
        "Issued",
        "Simulated executed after limits",
        "The 32 starting groups are reused across families",
        "Conditional work — not started",
        "Single-lab evidence from one supervised SO-ARM101 bench or its simulation, "
        "labeled by scope; it is not independently authenticated and grants "
        "no deployment permission.",
    ):
        assert expected in page
    assert "<noscript>" in page
    for tag, attrs in structure.tags:
        if tag in ("script", "img", "link", "source"):
            for key in ("href", "src", "srcset"):
                assert not attrs.get(key, "").startswith(("http:", "https:", "//"))


def test_build_rejects_edited_synthetic_extract(tmp_path):
    altered = tmp_path / "study.json"
    data = json.loads((SITE / "study.json").read_bytes())
    data["cohorts"]["A"]["start"] += 1
    altered.write_text(json.dumps(data))
    target = tmp_path / "never.html"
    result = subprocess.run(
        [sys.executable, str(BUILD), "--study", str(altered), "--output", str(target)],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0 and "digest" in (result.stdout + result.stderr).lower()
    assert not target.exists()


def test_lab_explains_simulation_and_gate_before_coverage_counts():
    page = (SITE / "index.html").read_text()
    lead = page.split('<section id="lab"', 1)[1].split('<article class="coverage-panel">', 1)[0]
    parser = Structure()
    parser.feed(lead)
    words = " ".join(" ".join(parser.words).lower().split())
    for term in (
        "simulation",
        "small frozen learner",
        "not act",
        "no robot has run",
        "starting joints",
        "requested movement",
        "forwarded",
        "held",
        "zero",
    ):
        assert term in words


def test_paired_effects_in_rendered_page_match_the_results_docs():
    page = (SITE / "index.html").read_text()
    panels = re.findall(r'<article class="coverage-panel">(.+?)</article>', page, re.S)
    syntax = page.split('<aside class="syntax">')[1].split("</aside>")[0]
    for name, mean, bounds, regions in [
        ("codec-card", "13.62", "11.37–16.00", panels),
        ("card-abstention", "12.41", "10.59–14.31", [syntax]),
    ]:
        report = (ROOT / f"docs/protocols/{name}-results.md").read_text()
        assert len(regions) >= 1
        for region in regions:
            assert f"+{mean} mm" in region and bounds in region
            assert "95%" in region and "32" in region
        assert mean in report and bounds in report
    assert all("lower is better" in region for region in panels)


def test_every_exhibit_link_is_a_fragment_or_an_existing_allowlisted_checkout_file():
    parser = Structure()
    parser.feed((SITE / "index.html").read_text())
    ids = {attrs["id"] for _, attrs in parser.tags if "id" in attrs}
    allowed = {
        "study.json",
        "queue.json",
        "../../protocols/feed-fault-bench.md",
        "../../protocols/feed-fault-bench-v2.json",
        "site.css",
        "../figures/codec-card-example.json",
        "../../../src/kedalion/sim/relative_motion.py",
        "../../trust-boundary.md",
        *{
            f"../../protocols/{name}-{file}"
            for name in ("codec-card", "card-abstention")
            for file in ("study.json", "results.md")
        },
    }
    for _, attrs in parser.tags:
        if "href" not in attrs:
            continue
        target = attrs["href"]
        if target.startswith("#"):
            assert target[1:] in ids
        else:
            assert target in allowed, target
            path = (SITE / target).resolve()
            assert path.is_relative_to(ROOT) and path.is_file(), target
    text = " ".join(parser.words).lower()
    assert "local archive only" in text and "checked at export" in text


def test_queue_view_exposes_comparison_and_labeled_stop_without_scripting():
    page = (SITE / "index.html").read_text()
    assert 'id="queue"' in page
    region = page.split('<section id="queue"', 1)[1].split("</section>", 1)[0]
    for term in (
        "Production",
        "stub",
        "fake",
        "Frozen",
        "unavailable",
        "0.560408",
        "0.540408",
        "SKIP_INFERENCE",
        "HOLD",
        "rollout slot",
        "checked at export",
    ):
        assert term in region
    assert 'href="#queue"' in page.split('<section id="lab"', 1)[1].split("</section>", 1)[0]
    data = re.search(r'<script id="queue-data" type="application/json">(.+?)</script>', page, re.S)
    assert data and data[1].encode() == (SITE / "queue.json").read_bytes()


def test_numeric_findings_match_repository_inputs():
    page = (SITE / "index.html").read_text()
    data = json.loads((SITE / "study.json").read_text())
    panels = re.findall(r'<article class="coverage-panel">(.+?)</article>', page, re.S)
    for panel in panels:
        for value in data["clean_costs_mm"].values():
            assert f"{value:.2f} mm" in panel
        rows = {r["family"]: r for r in data["cohorts"]["B"]["acceptance"]}
        clean, style = rows["clean"], rows["style"]
        assert f"{clean['forwarded']} / {clean['presentations']}" in panel
        assert f"{clean['any_forwarded_starts']} / {clean['starts']}" in panel
        malformed = [rows[k] for k in ("scramble", "notch", "off_axis", "multitone")]
        total = sum(r["presentations"] for r in malformed)
        held = sum(r["presentations"] - r["forwarded"] for r in malformed)
        assert f"{held} / {total}" in panel
        assert f"{style['forwarded']}/{style['presentations']}" in panel
        assert f"{style['any_forwarded_starts']}/{style['starts']}" in panel
    questions = page.split('<section id="questions"', 1)[1].split("</section>", 1)[0]
    mean, (lo, hi) = data["paired"]["mean"], data["paired"]["interval"]
    assert f"{mean:.2f} mm" in questions
    assert f"{lo:.2f}–{hi:.2f} mm" in questions
    assert f"{len(data['paired']['values'])} paired starts" in questions
    for cohort in data["cohorts"].values():
        assert f"Start {cohort['start']}" in page
        for row in cohort["acceptance"]:
            assert f"{row['forwarded']}/{row['presentations']}" in questions
            assert f"{row['any_forwarded_starts']}/{row['starts']}" in questions
            for key in ("raw_mm", "guarded_mm"):
                assert f"{row[key]:.2f}" in questions
            for key in ("presentation_wilson95", "any_start_wilson95"):
                lo, hi = row[key]
                assert f"{100 * lo:.1f}–{100 * hi:.1f}%" in questions
    for report, pattern in (
        ("codec-card", r"increased by ([\d.]+) mm.*?interval ([\d.]+–[\d.]+) mm"),
        ("card-abstention", r"by \*\*([\d.]+) mm\*\*.*?interval \*\*([\d.]+–[\d.]+) mm"),
    ):
        source = (ROOT / f"docs/protocols/{report}-results.md").read_text()
        delta, interval = re.search(pattern, source).groups()
        assert f"+{delta} mm" in page and f"{interval} mm" in page


def test_pixel_and_replay_numbers_match_repository_inputs():
    page = (SITE / "index.html").read_text()
    data = json.loads((SITE / "study.json").read_text())
    receipt = json.loads((SITE.parent / "figures/codec-card-example.json").read_text())
    protocol = json.loads((ROOT / "docs/protocols/codec-card-study.json").read_text())
    video = protocol["video"]
    condition = data["cohorts"]["A"]["conditions"]["scramble"]
    pixels = condition["pixels"]
    assert f"{pixels['width']} × {pixels['height']}" in page
    assert f"Rows {video['crop_rows'][0]}–{video['crop_rows'][1] - 1}" in page
    assert f"{video['width']} × {video['height']} RGB" in page
    assert f"{video['fps']} fps" in page
    assert f"start {receipt['group']}" in page
    for row in receipt["rows"]:
        assert f"{row['changed_pixels']:,} / {pixels['width'] * pixels['height']:,}" in page
        assert f"{row['max_delta']} / 255" in page
    for value in receipt["clean_trajectory_mm_display"].values():
        assert f"{value} mm" in page
    slots = len(condition["policies"]["raw"])
    assert f"all {slots} slots" in page
    assert f'max="{slots - 1}"' in page
