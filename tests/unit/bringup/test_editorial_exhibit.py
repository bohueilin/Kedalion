"""The portable editorial edition can be rebuilt outside the checkout."""

import base64
import hashlib
import json
import re
import struct
import subprocess
import sys
from html import unescape
from pathlib import Path

import pytest

from kedalion.evidence.scope import EVIDENCE_BOUNDARY

ROOT = Path(__file__).resolve().parents[3]


def test_portable_edition(tmp_path):
    outputs = []
    for name in ("first", "again"):
        directory = tmp_path / name
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools/build_website_prototype.py"),
                "--exhibit-dir",
                str(directory),
            ],
            check=True,
        )
        outputs.append(
            {
                p.relative_to(directory): hashlib.sha256(p.read_bytes()).digest()
                for p in directory.rglob("*")
                if p.is_file()
            }
        )
    assert outputs[0] == outputs[1]
    committed = ROOT / "docs/design/exhibit"
    assert outputs[0] == {
        p.relative_to(committed): hashlib.sha256(p.read_bytes()).digest()
        for p in committed.rglob("*")
        if p.is_file()
    }
    for route in ROUTES:
        assert Path(route + ".html") in outputs[0]
    assert (tmp_path / "first/roadmap.html").read_text().count('class="owner-step"') == 44


def test_evidence_scope_and_source_availability(tmp_path):
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools/build_website_prototype.py"),
            "--exhibit-dir",
            str(tmp_path),
        ],
        check=True,
    )
    inspect = (tmp_path / "inspect.html").read_text()
    assert inspect.count("<h1>") == 1
    assert "<title>Replay a decision · Kedalion</title>" in inspect
    for section in ("lab", "queue", "replay", "questions", "trace", "readiness"):
        opening = inspect.split(f'<section id="{section}"', 1)[1].split("</h2>", 1)[1]
        assert re.match(r'\s*<(p|span) class="result-scope">', opening), section
    assert "task-signed teacher increment" in inspect
    assert "Simulated executed after limits" in inspect
    findings = (tmp_path / "findings.html").read_text()
    placement = (ROOT / "docs/protocols/task1-placement-study.md").read_text()
    result = placement.split("## Results\n\n", 1)[1].split(" The table", 1)[0]
    load = re.search(r"\d+ g load", result)[0]
    grouped = f'<span class="quantity">{load}</span>'
    assert result.replace(load, grouped) in findings
    assert result in findings.replace(grouped, load)
    terminal = re.search(r"All \d+ cooperative handover terminals.*?\.", placement)[0]
    assert terminal in findings
    receipts = json.loads((ROOT / "docs/design/prototype/exhibit_evidence.json").read_text())
    act = next(card for card in receipts["cards"] if card["id"] == "act")
    assert act["result"] in findings
    assert "Kept private" in findings and 'href="exhibit_evidence.json"' in findings
    assert sorted(x.name for x in (tmp_path / "sources").iterdir()) == sorted(
        x.name for x in (ROOT / "docs/design/exhibit/sources").iterdir()
    )


@pytest.mark.parametrize(
    ("before", "after"),
    [("Five of 27", "Four of 26"), ("120 g load", "119 g load"), ("All 24", "All 23")],
)
def test_placement_claims_follow_repository_source(tmp_path, monkeypatch, before, after):
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    from build_editorial_exhibit import build
    from build_website_prototype import SITE, generate

    source = ROOT / "docs/protocols/task1-placement-study.md"
    read_text = Path.read_text

    def changed_source(path, *args, **kwargs):
        text = read_text(path, *args, **kwargs)
        return text.replace(before, after) if path == source else text

    monkeypatch.setattr(Path, "read_text", changed_source)
    build(tmp_path, generate, SITE / "study.json", SITE / "queue.json")
    assert after in (tmp_path / "findings.html").read_text()


def test_findings_keep_scope_and_authority_qualifiers():
    exhibit = ROOT / "docs/design/exhibit"
    findings = (exhibit / "findings.html").read_text()
    assert "Sim-only · Deterministic model" in _text(_article(findings, "placement"))
    assert "across the enrolled queue and response settings" in findings
    trust = (exhibit / "trust.html").read_text()
    assert "No permission has been issued." in trust
    parts = (exhibit / "rig.html").read_text().split("What will be on it</h2>", 1)[1]
    arms = re.findall(r"<p>(.*?)</p>", parts)[:4]
    assert all(re.match("(Will|A person will) ", arm) for arm in arms), arms


EXHIBIT = ROOT / "docs/design/exhibit"
ROUTES = (
    "index",
    "rig",
    "how",
    "findings",
    "corrections",
    "roadmap",
    "trust",
    "inspect",
    "investors",
    "404",
)


def _page(name):
    return (EXHIBIT / f"{name}.html").read_text()


def _article(page, key):
    return page.split(f'id="{key}">', 1)[1].split("</article>", 1)[0]


def _card(key):
    receipts = json.loads((ROOT / "docs/design/prototype/exhibit_evidence.json").read_text())
    return next(card for card in receipts["cards"] if card["id"] == key)


def _text(html):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", "", html)))


def test_home_names_one_object_and_keeps_the_drawing_planned():
    home, bench = _page("index"), _page("rig")
    assert "a 3D-printed copy of the handled basket from an espresso machine" in _text(home)
    assert "This is a drawing, not a result. No arm has been powered." in home
    for page in (home, bench):
        assert "espresso basket" not in page
    assert "A printed copy of a portafilter, the handled filter holder of an espresso" in bench
    assert "This is a plan. The arms, the camera and the dock are not drawn to scale." in bench
    assert "The basket goes in within ±15° of the mark, and then turns past it." in bench
    task = bench.split("The task has four parts,", 1)[1].split("</section>", 1)[0]
    assert "Seat it within ±15° of the mark" in _text(task) and "Turn it past the mark" in task
    assert task.count("<i></i>") == 4 and "No physical result recorded." in task


def test_every_page_states_its_scope_and_offers_a_way_to_reply():
    for route in ROUTES:
        page = _page(route)
        states = re.findall(r'<p class="state[^"]*">(.*?)</p>', page)
        assert len(states) == 1 and "No arm has been powered." in states[0], route
        assert "Rung" not in page
        footer = _text(page.split("<footer>", 1)[1])
        for words in ("no physical result yet", "Nothing here is permission to deploy."):
            assert words in footer, route
        assert page.count('href="https://www.linkedin.com/in/bohueilin"') == 1
        assert page.count('href="mailto:bohueilin@originphysicalai.com"') == 1, route
        assert "<address>bohueilin@originphysicalai.com</address>" in page, route
        assert 'class="talk" href="#talk"' in page and page.count('id="talk"') == 1


def test_pages_load_nothing_from_other_sites_and_run_no_script_inline():
    for route in ROUTES:
        page = _page(route)
        policy = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', page)[1]
        fade = re.search(r"<style>(.*?)</style>", page)[1]  # The one rule that stands in the page.
        digest = base64.b64encode(hashlib.sha256(fade.encode()).digest()).decode()
        only = f"default-src 'none'; script-src 'self'; style-src 'self' 'sha256-{digest}'; "
        assert policy.startswith(only), route
        assert ("connect-src 'self'" in policy) == (route == "trust"), route
        loaded = re.findall(
            r'<(?:script|img)[^>]* src="([^"]+)"|<link rel="(\w+)" href="([^"]+)"', page
        )
        for source, rel, href in loaded:
            assert rel == "canonical" or not re.match(r"(https?:)?//", source + href), route
        assert page.count("<style") == 1 and not re.search(r"\sstyle=|\son\w+=", page), route
        for script in re.findall(r"<script([^>]*)>", page):
            assert "src=" in script or 'type="application/json"' in script, route


def test_every_link_inside_the_site_leads_somewhere():
    pages = {path.name: path.read_text() for path in EXHIBIT.glob("*.html")}
    for name, page in pages.items():
        for href in re.findall(r'(?:href|src)="([^"]+)"', page):
            if re.match(r"https?://|data:|mailto:", href):
                continue
            file, _, anchor = href.partition("#")
            # GitHub shows 404.html at any wrong address, so its links start from the site's root.
            assert not file or file.startswith("/Kedalion/") == (name == "404.html"), (name, href)
            file = file.removeprefix("/Kedalion/")
            assert not file or (EXHIBIT / file).is_file(), (name, href)
            if anchor:
                assert f'id="{anchor}"' in pages[file or name], (name, href)


def test_pictures_for_readers_without_scripts_exist_at_their_stated_size():
    shown = {"card.jpg": (1200, 630), "card-investors.jpg": (1200, 630)}
    for route in ROUTES:
        for block in re.findall(r'<noscript class="plain">(.*?)</noscript>', _page(route), re.S):
            for tag in re.findall(r"<img [^>]+>", block):
                source, width, height, alt = re.search(
                    r'src="([^"]+)" width="(\d+)" height="(\d+)" alt="([^"]+)"', tag
                ).groups()
                assert alt.startswith("Drawing"), source
                shown[source] = (int(width), int(height))
    assert len(shown) == 7
    for route in ROUTES:
        assert '<meta property="og:image:alt" content="Drawing. ' in _page(route), route
    for source, size in shown.items():
        # A JPEG states its height, then its width, in its frame header.
        frame = re.search(rb"\xff[\xc0\xc2]..\x08(....)", (EXHIBIT / source).read_bytes(), re.S)
        assert struct.unpack(">HH", frame[1])[::-1] == size, source


def test_ball_counts_follow_the_study_and_the_fixed_camera_is_never_blamed():
    study = (ROOT / "docs/protocols/continuous-sphere-catch.md").read_text()
    rows = dict(re.findall(r"^\| (.+?) \| 48 \| \d+ \| \d+ \| (\d+) \|$", study, re.M))
    ideal = rows["Object-centered optical diagnostic, native samples, keyed target reaction"]
    fixed = rows["Fixed camera, native samples, keyed target reaction"]
    assert (ideal, fixed) == ("2", "0")
    home, finding = _text(_page("index")), _text(_article(_page("findings"), "ball"))
    assert "2 of 48 trials showed all four signs" in home
    assert "Both had a camera assumed to follow the ball perfectly" in home
    assert "A fixed camera never found all four." in home
    assert "There was no dock." in home and "There was no handle." in home
    assert "One simulation can’t say how often this would happen on real arms." in home
    assert "With ideal tracking and every sample read, it found all four in 2 of 48" in finding
    assert "0 of 48 did with a fixed camera" in finding
    assert "used the same disjoint held-out layout" in study
    assert "Both trials came from one layout, with a 120 g and a 150 g ball and no" in finding
    slowed = (ROOT / "docs/protocols/custody-seating-observations.md").read_text()
    assert "24/24 disjoint native-friction cases and 12/24 disjoint zero-setting" in slowed
    for page in (home, finding, _text(_page("investors"))):
        assert "took a falling ball for a handover in 12 of the 24 trials without friction" in page
    for page in (home, _text(_page("investors"))):
        assert "With normal friction that hand did hold the ball, and none of those 24" in page
        assert "both trials with all four signs came from one layout" in page
    assert "With ideal tracking or a fixed camera, the software took a falling ball" in finding
    assert "In the 24 with normal friction, the second hand did hold the ball" in finding
    assert "The software then took the landing for seating, but never saw all four" in finding
    assert "a solid sphere fell from two hands onto a flat plane" in finding
    assert "still fell **1.166 m in half a second**" in slowed
    assert "it fell 1.17 m, only 7 cm less than with no hand there at all" in finding


def test_every_hole_is_one_case():
    shape = r'aria-label="(\d+) [a-z ]+, (\d+) (?:filled|changed|went wrong)">(.*?)</svg>'
    figures = re.findall(shape, _page("findings"))
    assert len(figures) == 15
    home = _page("index")
    figures += re.findall(shape, home)
    assert figures[15][:2] == ("175", "50")
    for total, lit, holes in figures:
        on = holes.count('class="on"')
        assert (on + holes.count('class="off"'), on) == (int(total), int(lit))
    assert home.split('<div class="lamps"', 1)[1].split("</div>", 1)[0].count("<i>") == 44


def test_camera_repair_counts_follow_the_protocol():
    protocol = " ".join((ROOT / "docs/protocols/feed-fault-bench.md").read_text().split())
    assert "The paired correction changes all 50 camera-stop and absent-frame cases." in protocol
    assert "Every metric in the other 125 paired cases is identical." in protocol
    home = _text(_page("index"))
    assert "its 175 cases showed the fault." in home
    assert "50 changed as intended and 125 stayed the same." in home


def test_camera_correction_leads_to_the_timing_comparison():
    corrections = _page("corrections")
    camera = _article(corrections, "camera")
    assert (
        '<a href="inspect.html#queue">Compare stopped-camera timing on software stand-ins</a>'
        in camera
    )
    assert "findings.html#faults" not in corrections
    for key, target in (("recorder", "recorder"), ("shutdown", "shutdown"), ("pacing", "recorder")):
        assert f'<a href="findings.html#{target}">' in _article(corrections, key), key
    findings = _page("findings")
    for key in ("recorder", "shutdown"):
        assert f'<a href="corrections.html#{key}">' in _article(findings, key), key
    assert "the fix moved HOLD from five ticks after onset to four." in camera
    inspect = _page("inspect")
    queue = inspect.split('<section id="queue"', 1)[1].split("</section>", 1)[0]
    assert "the software stopped 5 ticks after the camera did. Now it is 4." in queue
    assert "Software stand-ins for the model and the devices" in queue
    faults = _article(findings, "faults")
    assert '<a href="corrections.html#camera">Read how the camera check was corrected</a>' in faults


def test_queue_lead_is_short_and_stays_under_the_question_and_scope():
    queue = _page("inspect").split('<section id="queue"', 1)[1].split("</section>", 1)[0]
    lead = (
        '<p class="lede">For a few ticks of simulated time, the software still sends moves it had '
        "already queued.</p>"
    )
    assert lead in queue
    assert "A handover needs current observations" not in queue
    assert queue.index('class="result-scope"') < queue.index('id="queue-failure"')
    assert (
        queue.index('id="queue-failure"') < queue.index(lead) < queue.index('id="queue-evidence"')
    )


def test_findings_missing_frame_timing_follows_the_shipped_protocol():
    protocol = (ROOT / "docs/protocols/feed-fault-bench.md").read_bytes()
    assert (EXHIBIT / "sources/feed-fault-bench.md.txt").read_bytes() == protocol
    text = " ".join(protocol.decode().split())
    assert "Missing current frames trigger a fault on the onset dispatch." in text
    assert "| Camera frame and timestamp absent | 0 | 0 | 0 |" in text
    assert "For absent frames, the initial fault moves from onset+1 to onset" in text
    enrolled = re.search(r"Each row represents all (\d+) enrolled onset ticks\.", text)[1]
    held, cases, frozen, total = re.findall(r"\d+", _card("faults")["result"])
    assert held == cases == enrolled
    finding, home = _text(_article(_page("findings"), "faults")), _text(_page("index"))
    assert (
        "When a picture went missing, the repaired software ordered a stop and raised a fault at "
        f"once, in {held} of {cases} cases. When the picture froze but its timestamps kept moving, "
        f"it ordered a stop in {frozen} of {total}." in finding
    )
    assert "Software stand-ins · Fixed list of faults" in finding
    assert "Exact counts for these cases." in finding
    assert "Physical stopping distance was unmeasured." in finding
    assert "Stopping keeps the motors on, at the last target." in finding
    assert "takes power away from the follower arms" in _text(_page("how"))
    assert f"at once when a picture went missing, in {held} of {cases} cases." in home
    assert f"its timestamps kept moving, it ordered a stop in {frozen} of {total}." in home
    assert "they can’t say how far a real arm would move before it stopped." in home


@pytest.mark.parametrize("counts", [("24/24", "13/24"), ("24/24", "12/25"), ("23/24", "13/24")])
def test_the_build_stops_when_the_two_ball_studies_disagree(monkeypatch, counts):
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    from build_editorial_exhibit import ball_counts

    said = "{} disjoint native-friction cases and {} disjoint zero-setting cases"
    before, after = said.format("24/24", "12/24"), said.format(*counts)
    read_text = Path.read_text
    monkeypatch.setattr(Path, "read_text", lambda path: read_text(path).replace(before, after))
    with pytest.raises(ValueError, match="falling-ball study"):
        ball_counts()


def test_policy_and_image_findings_follow_their_cards():
    home, findings = _text(_page("index")), _page("findings")
    count, total, starts = re.findall(r"\d+", _card("act")["result"])
    act = _text(_article(findings, "act"))
    assert (
        f"On each of the same {starts} starts, {count} of {total} tracked it less closely than the "
        "receiving arm did by holding still." in act
    )
    assert "Sim-only · Image tracking · Learning on generated data" in act
    assert "Contact, grip and handover were outside this test." in act
    assert "Twelve trained models lost to an arm that stood still" in act
    assert _card("act")["result"] in act and _card("act")["interval"] in act
    assert f"All {count} of {total} stayed farther from the target, on average, than an arm" in home
    assert f"the same {starts} starts for each model. No grasp was tested." in home
    groups, groups_total, _ = re.findall(r"\d+", _card("codec")["result"])
    codec = _text(_article(findings, "codec"))
    assert f"it refused every clean card, in {groups} of {groups_total} start groups." in codec
    assert "Sim-only · AV1 and one crop" in codec
    assert "Group-level Wilson 95% interval 89.3%–100.0%." in codec
    setup = (ROOT / "docs/protocols/codec-card-results.md").read_text()
    assert "eight other starts (27916–27923) and admitted 2/32 clean primary images" in setup
    assert "In an earlier run on eight other starts, 2 of 32 clean cards did too." in codec
    assert _card("codec")["result"] in codec
    geometry = re.findall(r"\d+\.\d+", _card("geometry")["result"])
    for page in (home, act):
        assert f"Knows the exact geometry {geometry[0]}" in page
        assert f"Stands still {geometry[1]}" in page
        assert f"One group of trained models {geometry[2]}–{geometry[3]}" in page
    assert "when the simulated arm made each movement in full. So the target could" in act


def test_the_roadmap_claims_no_finished_step():
    home, roadmap, trust = map(_page, ("index", "roadmap", "trust"))
    assert "Each one needs a recorded result, and none is done." in home
    assert roadmap.count("Pending · No result recorded") == 43
    assert roadmap.count("Next · No result recorded") == 1
    assert "Step 11 is the first time a motor is switched on." in roadmap
    assert "None is done yet." in roadmap
    for page in (home, roadmap):
        assert "It hasn’t been approved or run." in page
    first_power = roadmap.split('id="step-11"', 1)[1].split("</div>", 1)[0]
    assert "In the lab’s list: First servo power" in first_power
    assert "Only a person can start a session." in trust
    assert EVIDENCE_BOUNDARY in trust


def test_corrections_use_plain_words_and_keep_the_technical_record():
    corrections = _page("corrections")
    assert "The camera check comes first. The rest run from newest to oldest." in corrections
    pacing = (ROOT / "docs/protocols/recorder-controlled-repeat.md").read_text()
    assert "## Registered production recorder amendment · December 7, 2026" in pacing
    assert "A follow-up registered on 7 December checks" in _article(corrections, "pacing")
    recorder, shutdown = _article(corrections, "recorder"), _article(corrections, "shutdown")
    plain = [_text(e.split('<details class="source">', 1)[0]) for e in (recorder, shutdown)]
    for words in (
        "My first report left out a run that had been interrupted, and didn’t mention other work "
        "the computer was doing.",
        "The new report keeps that run apart from the scored runs. The original recorder stayed in "
        "place.",
        "Still open. The comparison required the computer to enter its idle state on its own. For "
        "the original recorder, the runs assigned to that condition used a forced setting instead.",
        "Software stand-ins · Shared Mac",
    ):
        assert words in plain[0], words
    for words in (
        "An interrupted save could leave a recording unreadable",
        "A later interruption could prevent the software from reopening rows already listed in "
        "the index.",
        "Cleanup now keeps the rows that were in the index before the interruption.",
        "Still open. Physical power loss remains untested.",
    ):
        assert words in plain[1], words
    for words in ("natural-idle", "stock", "positive control", "unindexed", "indexed prefix"):
        assert words not in plain[0] + plain[1], words
    assert "Software regression test" in shutdown
    for words in (
        "The first account left out an interrupted natural-idle attempt and other work on the "
        "host.",
        "The stock recorder stayed in place.",
        "The registered positive control was missing. Neither stock control ran under natural "
        "idle.",
        "An interrupted save could leave an unindexed tail",
        "A later interruption could prevent the reader from reopening indexed rows.",
        "Cleanup now preserves the indexed prefix.",
    ):
        assert words in recorder + shutdown, words


def test_arm_reach_finding_quotes_its_summary_and_keeps_the_limit():
    source = ROOT / "docs/protocols/arm-reach-study.md"
    summary = source.read_text()
    result = summary.split("## Results\n\n", 1)[1].split("\n", 1)[0]
    limit = summary.split("## Limits\n\n", 1)[1].split("\n", 1)[0]
    findings = _page("findings")
    reach = _article(findings, "reach")
    assert re.sub(r'<span class="quantity">(.*?)</span>', r"\1", reach).count(result) == 1
    assert limit in reach
    for words in (
        "Zero confirmations leave route feasibility open.",
        "no forbidden collision at recorded positions",
        "Clearance between positions remained unresolved.",
        "No grasp stability, force or load transfer was tested.",
    ):
        assert words in limit, words
    reach_text = _text(reach)
    for words in (
        "Sim-only · Kinematics and geometry",
        "Both hands could reach the basket with the tips of the jaws. No full route was confirmed.",
        "failed a grip check first, so reach was never tried there.",
        "A second program replayed three of them and confirmed none.",
        "A route may still exist.",
        "Grip, force and load weren’t tested.",
        "Exact counts over a fixed list of cases.",
    ):
        assert words in reach_text, words
    for words in ("verified", "can hold", "on a joint limit", "arrangements passed"):
        assert words not in reach, words
    assert (EXHIBIT / "sources/arm-reach-study.md.txt").read_bytes() == source.read_bytes()
    assert "Arm reach study · public summary" in reach
    assert 'href="sources/arm-reach-study.md.txt"' in reach
    assert reach.count("Kept private") == 2
    placement = _text(_article(findings, "placement"))
    for words in (
        "All 24 handover poses taken from an earlier study brought the arms closer to each other",
        "In those poses both hands close on one virtual ball, not on the basket.",
        "For 17 of the 24 handover poses, the tightest limit stands in for a gap nobody has",
        "on paper its motors were strong enough for a 120 g load held still.",
        "No grip, route, seating or real motor strength was tested.",
    ):
        assert words in placement, words
    assert "has not been searched" not in findings
    assert 'id="reach"' not in _page("index")


def test_the_replay_page_names_every_tested_part_and_starts_no_line_with_a_full_stop():
    inspect = _page("inspect")
    study = json.loads((ROOT / "docs/protocols/feed-fault-bench-v2.json").read_text())
    *parts, last = study["components"]
    assert f"The parts under test were {', '.join(parts)} and {last}." in inspect
    assert "</details>." not in inspect
    assert "at one scale for both arms, and the scale changes with the card." in inspect


def test_most_holds_end_in_parking_and_only_some_faults_wait_for_a_person():
    rules = (ROOT / "docs/protocols/evaluation.md").read_text()
    assert "Any HOLD, including a pedal release or a cage hit,\nis followed after 60 s by" in rules
    how = _text(_page("how"))
    assert "the arm parks by itself. After some faults, it waits for a person instead." in how


def test_the_moves_say_what_passed_and_the_still_picture_shows_the_first_hand_open():
    how = _page("how")
    assert "In simulation, 8 of 16 cases passed a grip check, all at the tips of the jaws" in how
    assert "and the arms could reach all eight." in how
    assert 'alt="Drawing. The first hand has opened and is letting go' in how
