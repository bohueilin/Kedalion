"""The portable editorial edition can be rebuilt outside the checkout."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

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
    for route in ("index", "rig", "how", "findings", "corrections", "roadmap", "trust", "inspect"):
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
    assert "<title>Inspect · Kedalion</title>" in inspect
    for section in ("lab", "queue", "replay", "questions", "trace", "readiness"):
        opening = inspect.split(f'<section id="{section}"', 1)[1].split("</h2>", 1)[1]
        assert opening.lstrip().startswith('<p class="result-scope">'), section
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
    assert act["result"] in (tmp_path / "index.html").read_text()
    assert "Retained locally" in findings and 'href="exhibit_evidence.json"' in findings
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
    from build_website_prototype import SITE, STAGES, generate

    source = ROOT / "docs/protocols/task1-placement-study.md"
    read_text = Path.read_text

    def changed_source(path, *args, **kwargs):
        text = read_text(path, *args, **kwargs)
        return text.replace(before, after) if path == source else text

    monkeypatch.setattr(Path, "read_text", changed_source)
    build(tmp_path, generate, SITE / "study.json", SITE / "queue.json", STAGES)
    assert after in (tmp_path / "findings.html").read_text()


def test_findings_keep_scope_and_authority_qualifiers():
    exhibit = ROOT / "docs/design/exhibit"
    findings = (exhibit / "findings.html").read_text()
    assert "Sim-only placement in the deterministic model" in findings
    overview = (exhibit / "index.html").read_text()
    assert "across the enrolled queue and response settings" in overview
    trust = (exhibit / "trust.html").read_text()
    assert "No permission has been issued." in trust
    rig = (exhibit / "rig.html").read_text().split("Planned rig</h2>", 1)[1].split("</p>", 1)[0]
    assert all(word in rig for word in ("will share", "will capture", "will carry", "will seat"))
    inspect = (exhibit / "inspect.html").read_text()
    assert "With current timestamps" in inspect


EXHIBIT = ROOT / "docs/design/exhibit"
ROUTES = ("index", "rig", "how", "findings", "corrections", "roadmap", "trust", "inspect")


def _page(name):
    return (EXHIBIT / f"{name}.html").read_text()


def _article(page, key):
    return page.split(f'id="{key}">', 1)[1].split("</article>", 1)[0]


def _card(key):
    receipts = json.loads((ROOT / "docs/design/prototype/exhibit_evidence.json").read_text())
    return next(card for card in receipts["cards"] if card["id"] == key)


def test_home_names_one_object_and_keeps_the_drawing_planned():
    home, bench = _page("index"), _page("rig")
    assert (
        '<p class="deck">Kedalion will test whether two tabletop robot arms can learn from human '
        "demonstrations to pass a portafilter replica and turn it in a dock. A portafilter is the "
        "handled basket of an espresso machine.</p>" in home
    )
    for page in (home, bench):
        assert "espresso basket" not in page
        assert "The donor and receiver followers face a portafilter replica. Each follower" in page
        assert page.count("This is a plan.") == 1
    assert "This is a plan. Parts shown at different scales." in bench
    assert home.count(">Portafilter replica</text>") == 3
    assert home.count(">Dock</text>") == 3 and "Dock · ±15°" not in home
    assert (
        "<figcaption>A person would guide the two leaders. The followers would copy their "
        "movements. At the dock, the receiver would seat the replica within ±15° of the mark, "
        "then turn it past the mark.</figcaption>" in home
    )
    assert "<figcaption>Parts shown at different scales.</figcaption>" in bench
    assert "Seat within ±15° of the mark, then turn past it." in bench
    assert "Seat it within ±15° of the mark" in bench and "Turn it past the mark" in bench
    assert "<p>A portafilter is the handled basket of an espresso machine.</p>" in bench
    assert bench.count("No physical result recorded.") == 4


def test_status_band_states_the_scope_without_an_unexplained_rung():
    for route in ROUTES:
        band = _page(route).split('aria-label="Project status">', 1)[1].split("</div>", 1)[0]
        assert band.startswith("\n<span>Sim-only</span><i></i><span>No arm powered</span><i></i>\n")
        assert "Rung" not in band
        assert 'href="roadmap.html#step-1" aria-label="Step 1 open · Backup and restore"' in band
    for route in ROUTES:
        assert (
            "<footer><p>Kedalion · Local exhibit · No physical result · Simulation, fake-device, "
            "host-measured and software-test evidence</p>" in _page(route)
        )


def test_camera_correction_leads_to_the_timing_comparison():
    corrections = _page("corrections")
    camera = _article(corrections, "camera")
    assert (
        '<b>Evidence</b><br><a href="inspect.html#queue">Compare stopped-camera timing on fake '
        "devices</a>" in camera
    )
    assert "<b>Evidence</b> ·" not in camera
    assert "findings.html#faults" not in corrections
    for key, target in (
        ("recorder", "recorder"),
        ("shutdown", "shutdown"),
        ("pacing", "recorder"),
        ("cleanup", "shutdown"),
    ):
        evidence = _article(corrections, key)
        assert (
            f'<b>Evidence</b> · <a href="findings.html#{target}">Read the finding</a>' in evidence
        )
    for key in ("recorder", "shutdown"):
        home_evidence = _article(_page("index"), key)
        assert f'<b>Evidence</b> · <a href="corrections.html#{key}">Read the correction</a>' in (
            home_evidence
        )
    assert "the fix moved HOLD from five ticks after onset to four." in camera
    inspect = _page("inspect")
    queue = inspect.split('<section id="queue"', 1)[1].split("</section>", 1)[0]
    assert "With current timestamps, stopped-camera HOLD fell from" in queue
    assert "Fake-device simulation" in queue
    faults = _article(_page("findings"), "faults")
    assert '<a href="corrections.html#camera">Read the stopped-camera correction</a>' in faults


def test_queue_lead_is_short_and_stays_under_the_question_and_scope():
    queue = _page("inspect").split('<section id="queue"', 1)[1].split("</section>", 1)[0]
    lead = '<p class="lede">Queued targets can still be issued.</p>'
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
    findings = _article(_page("findings"), "faults")
    assert (
        "When frames were missing, HOLD and FAULT occurred on the same tick in "
        f'<span class="quantity">{held} of {cases}</span> cases. Frozen picture content triggered '
        f'HOLD in <span class="quantity">{frozen} of {total}</span> cases.' in findings
    )
    home = _article(_page("index"), "faults")
    held_html = f'<span class="quantity">{held} of {cases}</span>'
    assert f"Absent frames triggered HOLD in {held_html}" in home
    assert "FAULT" not in home
    for card in (findings, home):
        assert "Fake devices · Software fixture · Fixed fault matrix" in card
        assert '<p class="interval">Exact counts for these cases.</p>' in card
        assert "Physical stopping distance was not measured." in card
    assert "It does not switch off motor power." not in findings


def test_home_explains_the_comparison_power_and_next_decision():
    home, findings = _page("index"), _page("findings")
    count, total, starts = re.findall(r"\d+", _card("act")["result"])
    act = _article(home, "act")
    assert (
        f'<p class="result">On each of the same {starts} starts, <span class="quantity">{count} '
        f"of {total}</span> saved image policies tracked the target less closely than the "
        "receiving arm did by holding still.</p>" in act
    )
    assert 'class="count"' not in act
    assert (
        f'<span class="count"><span class="quantity">{count} of {total}</span></span> frozen '
        "checkpoints tracked less closely than a stationary receiver" in _article(findings, "act")
    )
    assert "Sim-only · Image tracking · Learning on generated data" in act
    assert "The same starts were reused across conditions. No grasp was tested." in act
    assert "For one checkpoint, mean excess error was" in act
    assert "frozen checkpoints tracked less closely than a stationary receiver" in findings
    groups, groups_total, shown = re.findall(r"\d+", _card("codec")["result"])
    codec = _article(home, "codec")
    assert (
        "The check expected images saved without loss. After AV1 compression and decoding, it "
        f'rejected images of correctly drawn cards in <span class="quantity">{groups} of '
        f"{groups_total}</span> start groups, covering {shown} presentations." in codec
    )
    assert "Sim-only · AV1 and one crop" in codec
    assert "Group-level Wilson 95% interval 89.3%–100.0%." in codec
    assert "the lossless check rejected clean cards" in findings
    assert (
        '<p class="limit">HOLD keeps the current target with torque on. It does not switch off '
        "motor power. A fresh signal can carry an old picture. Physical stopping distance was not "
        "measured.</p>" in _article(home, "faults")
    )
    assert "CUT removes follower power through an independent relay." in _page("how")
    assert (
        "<p>Step 1 is open. The owner needs to name the archive that holds the preparation "
        "worksheets and evidence, choose an independent backup destination, complete and log the "
        "backup, then verify a restore. Authorizing a session is a separate decision.</p>" in home
    )
    assert "<p>A human authorizes a session separately.</p>" in home
    assert (
        '<p class="deck">Results from simulation, fake devices, the host computer and software '
        "tests. None is a physical result.</p>" in findings
    )


def test_home_corrections_use_plain_words_and_corrections_keep_the_record():
    home, corrections = _page("index"), _page("corrections")
    recorder, shutdown = _article(home, "recorder"), _article(home, "shutdown")
    assert (
        "<p><b>Before</b> · The recorder would save demonstrations. The first account left out an "
        "interrupted run when the computer entered its idle state on its own. It also left out "
        "other work on the computer.</p>" in recorder
    )
    assert (
        "<p><b>Change</b> · The revised account separates that attempt from the selected runs. "
        "The original recorder stayed in place.</p>" in recorder
    )
    assert (
        '<p class="limit">Still open · The comparison required the computer to enter its idle '
        "state on its own. For the original recorder, the runs assigned to that condition used a "
        "forced setting instead.</p>" in recorder
    )
    assert "<h3>An interrupted save could leave data outside the index</h3>" in shutdown
    assert (
        "<p><b>Before</b> · A later interruption could prevent the software from reopening rows "
        "already listed in the index.</p>" in shutdown
    )
    assert (
        "<p><b>Change</b> · Cleanup now keeps the rows that were in the index before the "
        "interruption.</p>" in shutdown
    )
    assert '<p class="limit">Still open · Physical power loss remains untested.</p>' in shutdown
    for words in ("natural-idle", "stock", "positive control", "unindexed", "indexed prefix"):
        assert words not in recorder + shutdown, words
    assert "Fake devices · Shared host" in recorder
    assert "Software regression test" in shutdown
    technical = _article(corrections, "recorder") + _article(corrections, "shutdown")
    for words in (
        "The first account left out an interrupted natural-idle attempt and other work on the "
        "host.",
        "The stock recorder stayed in place.",
        "The registered positive control was missing. Neither stock control ran under natural "
        "idle.",
        "<h2>An interrupted save could leave an unindexed tail</h2>",
        "A later interruption could prevent the reader from reopening indexed rows.",
        "Cleanup now preserves the indexed prefix.",
    ):
        assert words in technical, words


def test_arm_reach_finding_quotes_its_summary_and_keeps_the_limit():
    source = ROOT / "docs/protocols/arm-reach-study.md"
    summary = source.read_text()
    result = summary.split("## Results\n\n", 1)[1].split("\n", 1)[0]
    limit = summary.split("## Limits\n\n", 1)[1].split("\n", 1)[0]
    findings = _page("findings")
    reach = _article(findings, "reach")
    assert '<p class="kind">Sim-only · Kinematics and geometry</p>' in reach
    assert (
        "<h2>The simulation found shared poses for both arms. No full route was confirmed.</h2>"
        in reach
    )
    assert re.sub(r'<span class="quantity">(.*?)</span>', r"\1", reach).count(result) == 1
    assert f'<p class="limit">{limit}</p>' in reach
    for words in (
        "Zero confirmations leave route feasibility open.",
        "no forbidden collision at recorded positions",
        "Clearance between positions remained unresolved.",
        "No grasp stability, force or load transfer was tested.",
        "Exact counts over a fixed list of cases.",
    ):
        assert words in reach, words
    for words in ("verified", "can hold", "on a joint limit", "arrangements passed"):
        assert words not in reach, words
    assert (EXHIBIT / "sources/arm-reach-study.md.txt").read_bytes() == source.read_bytes()
    assert "Arm reach study · public summary" in reach
    assert 'href="sources/arm-reach-study.md.txt"' in reach
    assert reach.count("Retained locally") == 2
    placement = _article(findings, "placement")
    assert "For handover, that placement study checked only the inherited endpoints." in placement
    assert "has not been searched" not in findings
    assert 'id="reach"' not in _page("index")
