"""Compose the standalone story pages and package the existing offline inspection tools."""

import hashlib
import json
import re
import shutil
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "docs/design/prototype"
DESIGN = ROOT / "docs/plans/2026-11-03-manipulation-lab-design.md"
LEDGER = ROOT / "docs/plans/IMPLEMENTATION_NOTES.md"
ROUTES = {
    "index": "Overview",
    "rig": "Rig & task",
    "how": "How it works",
    "findings": "Findings",
    "corrections": "Corrections",
    "roadmap": "Roadmap",
    "trust": "Trust",
    "inspect": "Inspect",
}
OBSERVATIONS = """Named archive, independent backup, completed backup log and verified restore.
Recorded environment lock check with its exit status.
Recorded host permissions and camera-only prerequisite checks.
Camera acceptance receipt from the selected module.
Camera role bindings and observed photometric settings.
Codec measurements, decode checks and projected storage demand.
Recorded firmware build and observed USB-only MCU responses.
Observed adapter identities matched to the intended roles.
Observed relay contact and host-death timing on the USB-only bench.
Signed exclusion-zone and fixture inspection.
Observed follower supply readings and first power evidence.
Recorded firmware, timing, soak and measured velocity behavior.
Completed procurement inventory and reviewed Week-0 bundle.
Owner interpretation and frozen velocity conversion.
Measured complete payload mass for each approved object.
Recorded calibration and passive leader-to-follower mapping.
Compared pose sources with retained tracking observations.
Measured load response for the accepted payload.
Owner sign-off and frozen end-effector module configuration.
Measured hold load and tip force at factory settings.
Measured rest pose and settling on the padded fixture.
Recorded grasp current and pinch observations for each object.
Owner-selected protection values and decision record.
Power-cycle readback matching the frozen register manifest.
Measured and modeled cage poses with the acceptance comparison.
Connector temperature and observed power readings after teleoperation.
Supervised padded-fixture drop observation.
Retained bus-loss trials and observed outcomes.
Observed policy death, control death and thermal guard behavior.
Pilot recordings with retained review decisions.
Pilot false-reject measurements and frozen admission settings.
Pilot tracking and follower peak measurements on reviewed episodes.
Frozen measured speed caps and the supporting observations.
Immutable admitted demonstration episodes with their admission records.
Frozen warning level and observed gripper-gap measurements.
Retained natural-motion and synthetic-profile traces.
Retained jog sessions and chunk trials under the final configuration.
Training conditions and checkpoint lineage for the admitted dataset.
Selected checkpoint and its measured timing record.
Final SHADOW session with recorded operator and proposal behavior.
Separate autonomous stub timing record and promotion decision.
Frozen experiment specification, schedules and grading rubric.
Blinded same-checkpoint pilot outcomes and measured variation floor.
Sealed Stage A outcomes and portable evaluation evidence.""".splitlines()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def link(route, label):
    return f'<a href="{route}">{escape(label)} <span aria-hidden="true">↗</span></a>'


def source(label, path, included_sources):
    source_digest = digest(path)
    included = included_sources.get(source_digest)
    availability = (
        f'<a href="sources/{escape(included)}">Included document bytes</a>'
        if included
        else "Retained locally; document bytes omitted from this edition"
    )
    return (
        f'<details class="source"><summary>Source card · {escape(label)}</summary>'
        f"<p>{escape(path.name)} · {availability}. SHA-256 of the full "
        f"document</p><code>{source_digest}</code></details>"
    )


def page(route, title, intro, body):
    nav = "".join(
        f'<a href="{key}.html"'
        + (' aria-current="page"' if key == route else "")
        + f">{escape(name)}</a>"
        for key, name in ROUTES.items()
    )
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy"
 content="default-src 'none'; style-src 'self'; base-uri 'none'; form-action 'none'">
<title>{escape(ROUTES[route])} · Kedalion</title><link rel="stylesheet" href="editorial.css">
</head><body><a class="skip" href="#main">Skip to content</a><header><div class="bar">
<a class="brand" href="index.html">Kedalion</a><nav aria-label="Exhibit">{nav}</nav></div></header>
<main id="main"><p class="kicker">{escape(ROUTES[route])} / Bimanual learning lab</p>
<h1>{escape(title)}</h1><p class="intro">{escape(intro)}</p>{body}</main>
<footer>Kedalion · Local exhibit · Sim-only evidence
{link("inspect.html#trace", "Inspect a claim")}</footer></body></html>"""


def owner_rail(included_sources):
    steps = re.findall(r"^(\d+)\. \*\*(.+?)\.\*\*", LEDGER.read_text(), re.M)
    if [int(n) for n, _ in steps] != list(range(1, len(OBSERVATIONS) + 1)):
        raise ValueError("Owner procedure numbers or observation count changed")
    rows = "".join(
        f'<li class="owner-step"><div><b>{escape(label.split(" — ")[0])}</b>'
        f"<small>{'Open' if i == '1' else 'Pending'} · No result recorded</small></div>"
        f"<p>{escape(observation)}</p></li>"
        for (i, label), observation in zip(steps, OBSERVATIONS, strict=True)
    )
    return f'<h2>{len(steps)} owner steps</h2><ol class="rail">{rows}</ol>' + source(
        "Owner procedures", LEDGER, included_sources
    )


def section(title, content):
    return f"<section><h2>{escape(title)}</h2>{content}</section>"


def build(destination, generate, study, queue, stages):
    from export_website_evidence import render_findings

    evidence_path = SITE / "exhibit_evidence.json"
    if digest(evidence_path) != "5c330b932b24723d4f92878355b1ffb4b44d66ca0878d0191d75fd36278a4c4a":
        raise ValueError("Notebook projection digest differs")
    destination.mkdir(parents=True, exist_ok=True)
    inspect = destination / "inspect.html"
    generate(study, inspect, queue)
    legacy = inspect.read_text()
    diagram = re.search(r'<figure class="schematic">.*?</figure>', legacy, re.S)[0]
    # The portable edition includes the precise local sources referenced by Inspect.
    assets = destination / "sources"
    assets.mkdir(exist_ok=True)
    included_sources = {}
    for href in sorted(set(re.findall(r'href="(\.\./[^"]+)"', legacy))):
        path = (SITE / href).resolve()
        path.relative_to(ROOT)
        filename = path.name + ".txt" if path.suffix in {".py", ".md"} else path.name
        shutil.copyfile(path, assets / filename)
        included_sources[digest(assets / filename)] = filename
        legacy = legacy.replace(f'href="{href}"', f'href="sources/{filename}"')
    inspect.write_text(
        legacy.replace(
            '<nav aria-label="Primary">',
            '<nav aria-label="Primary"><a href="index.html">Overview</a>',
        )
    )
    for name in ("editorial.css", "replay.js", "site.css", "exhibit_evidence.json"):
        shutil.copyfile(SITE / name, destination / name)
    shutil.copyfile(study, destination / "study.json")
    shutil.copyfile(queue, destination / "queue.json")
    readme = ROOT / "README.md"
    motto = re.search(r"^\*\*(Model proposes\..*?)\*\*$", readme.read_text(), re.M)[1]
    arm_model = re.search(r"two (SO-ARM\d+) leader-follower pairs", readme.read_text())[1]
    clock = re.search(r"(\d+ Hz) actuation clock", DESIGN.read_text())[1]
    state = ROOT / "docs/plans/CURRENT_STATE.md"
    gate = ROOT / "docs/protocols/feed-fault-bench.md"
    shutdown = ROOT / "docs/protocols/shutdown-confirmation.md"
    receipts = json.loads((SITE / "exhibit_evidence.json").read_text())
    act_result = next(card["result"] for card in receipts["cards"] if card["id"] == "act")
    placement = ROOT / "docs/protocols/task1-placement-study.md"
    placement_text = placement.read_text()
    dock_result = placement_text.split("## Results\n\n", 1)[1].split(" The table", 1)[0]
    terminal_result = re.search(
        r"All \d+ cooperative handover terminals.*?\.", placement_text
    )[0]
    step = re.search(r"Owner Step (\d+) remains open", state.read_text())[1]
    entry = (
        '<div class="status"><b>Evidence rung · Sim-only</b><b>Nothing powered yet</b>'
        f"<b>Owner Step {step} · Open</b></div>"
        "<p>Close Step 1 with a named archive, independent backup, completed "
        "backup log and verified restore.</p>"
    )
    routes = (
        '<div class="routes">'
        + "".join(
            link(target + ".html", label)
            for target, label in (
                ("rig", "What are the arms learning?"),
                ("how", "How does a result earn trust?"),
                ("findings", "What has the lab learned?"),
            )
        )
        + "</div>"
    )
    goals = "".join(
        f"<li><b>{escape(stage)}</b><small>No physical result recorded</small></li>"
        for stage in stages
    )
    stop_actions = """<dl><dt>HOLD</dt><dd>Keep the current joint target with torque enabled.</dd>
<dt>PARK_THEN_RELEASE</dt><dd>Move toward the recorded rest pose.
Release requires a confirmed rest condition.</dd>
<dt>CUT</dt><dd>The planned independent relay would interrupt follower power.
Its monitoring contact supplies separate evidence.</dd></dl>"""
    chain = """<ol class="chain"><li>Inject a stopped camera on a fake rig.</li>
<li>Read the timestamp the monitor used at the selected tick.</li>
<li>Compare the proposed joint target with the target actually issued.</li>
<li>Trace that row to the retained extract and its digest.</li></ol>"""
    dates = {
        name: f"2026-12-{int(day):02d}"
        for day, name in re.findall(r"^## December (\d+) · (.+)$", state.read_text(), re.M)
    }

    def correction(key, title, text, path):
        return section(
            title,
            f'<p class="kicker">Original entry · {dates[key]}</p><p>{text}</p>'
            + source(title, path, included_sources),
        )

    ledger = correction(
        "controlled recorder and interruption follow-up",
        "Recorder pacing needed separate clock and storage checks",
        "A tighter control clock still left late image writes. The follow-up "
        "separated timing from storage and kept interrupted captures visible.",
        ROOT / "docs/protocols/recorder-controlled-repeat.md",
    )
    ledger += correction(
        "production queue and fault evidence",
        "A stopped camera reached HOLD a tick late",
        "The old monitor used the previous observation. The revised path reads "
        "the pending camera timestamps. The paired fault matrix retains both "
        "versions.",
        gate,
    )
    ledger += correction(
        "native timing and startup cleanup",
        "Shutdown could lose the original failure",
        "Cleanup now preserves the failed read alongside a failed release "
        "confirmation. The supervisor state, register readback and fake-device "
        "relay cut have separate records.",
        shutdown,
    )
    trust = section(
        "The evidence ladder",
        "<ol><li>Simulation only · current</li><li>Domain randomization · "
        "pending</li><li>Simulation validated against real data · "
        "pending</li><li>Supervised bench validation · pending</li></ol>",
    )
    ledger = (
        section(
            "The recorder replacement did not qualify",
            f'<p class="kicker">{escape(receipts["recorder_decision_date"])}</p>'
            + "<p>Original decision; the 2026-12-10 status correction "
            "distinguishes the interrupted attempt from the selected cells.</p>"
            + "<p>The recorder default is unchanged because the registered positive control "
            + "is missing: neither stock control ran under natural idle. The clock and storage "
            + "criteria did not decide the default.</p>"
            + link("findings.html#source-recorder", "Inspect recorder evidence"),
        )
        + section(
            "An interrupted save could leave an unindexed tail",
            f'<p class="kicker">{escape(receipts["correction_date"])}</p>'
            + "<p>Cleanup now preserves the indexed prefix.</p>"
            + link("findings.html#source-shutdown", "Inspect interrupted-save evidence"),
        )
        + ledger
    )
    states = re.findall(r"^\| ([a-z_]+) \| (.+?) \|$", readme.read_text(), re.M)
    notes = {
        "gate_verdict": "The gate reports whether its stated test passed.",
        "evidence_integrity": "The verifier checks whether the supplied records agree.",
        "authenticity": "A local digest check leaves authorship unverified.",
        "authorization": "A human issues permission for a single supervised session. "
        "No permission has been issued.",
        "deployment_permission": "This evidence grants no deployment permission.",
        "scope": "Read each result within its stated simulation or supervised-lab setting.",
        "authoritative_status": "No authoritative standing has been assigned.",
    }
    trust += section(
        "What a bundle can establish",
        "<dl>"
        + "".join(f"<dt>{escape(k)}</dt><dd>{escape(v)}<br>{notes[k]}</dd>" for k, v in states)
        + "</dl>",
    )
    trust += section(
        "How this exhibit is built",
        "<p>The offline builder packages registered evidence, original "
        "schematics and the existing replay. Each evidence card names its "
        "source. Inspect checks its embedded data locally before drawing "
        "interactive curves. A matching digest establishes local consistency. "
        "Authorship and physical session permission require separate "
        "evidence.</p>" + source("Trust states", readme, included_sources),
    )
    pages = {
        "index": (
            "Can two arms learn a handover?",
            "The planned tabletop lab will use four arms in two leader–follower "
            "pairs. The study asks whether the two followers can learn "
            "to pass and dock a lightweight portafilter replica from human "
            "demonstrations.",
            entry
            + '<div class="feature">'
            + diagram
            + f"<blockquote>{escape(motto)}</blockquote></div>"
            + f"<p>In generated-data simulation, {escape(act_result)} The placement model found "
            "isolated dock candidates. Every inherited "
            "handover terminal violated the modeled cage. Physical handover remains untested.</p>"
            + routes
            + source("Project scope and motto", readme, included_sources)
            + source("Owner status", state, included_sources),
        ),
        "rig": (
            "From one hand to the other",
            "In the planned rig, a person will guide two leader arms. The follower pair will "
            "reproduce the demonstration on a supervised tabletop.",
            diagram
            + section(
                "Planned rig",
                f"<p>{escape(arm_model)} leader–follower pairs will share a tabletop. "
                "Each leader will capture the demonstrator’s motion. The donor follower will carry "
                "the replica to the receiver, which will seat and rotate it at the marked dock.</p>"
                + source("Planned bench design", DESIGN, included_sources),
            )
            + section(
                "The physical task",
                '<ol class="goals">'
                + goals
                + "</ol><p>All milestones must occur in the same timed attempt. "
                "The marked dock gives the grader a visible reference.</p>"
                + source(
                    "Task rubric", ROOT / "docs/protocols/task1-milestones.md", included_sources
                ),
            )
            + section(
                "What the camera studies stand in for",
                "<p>Generated cue cards let us hold the starting joints fixed "
                "while changing what the learner sees. The intended bench "
                "learner is an Action Chunking Transformer. The cue-card "
                "replay uses a smaller pixel-and-joint learner.</p>"
                + link("inspect.html#replay", "Compare two commands"),
            ),
        ),
        "how": (
            "Who gets to move the arms?",
            "The policy proposes a chunk of actions. A separate supervisor "
            "owns the follower ports and decides which command reaches the "
            "rig.",
            section(
                "One control tick",
                f"<p>At the designed {clock} actuation clock the supervisor "
                "reads observations, checks liveness, selects a target and "
                "records the issued command. Policy inference runs off this "
                "clock.</p>" + source("Control architecture", DESIGN, included_sources),
            )
            + section("Three distinct stop actions", stop_actions)
            + section(
                "Follow a stopped-camera result",
                chain + link("inspect.html#queue", "Inspect the first held target"),
            ),
        ),
        "findings": (
            "What changed when we tested it?",
            "These notebook entries retain the comparison, the unit of "
            "observation and the boundary of each finding.",
            render_findings(receipts)
            + section(
                "Sim-only placement in the deterministic model",
                f"<p>{escape(dock_result)} {escape(terminal_result)} The "
                "finite solver used a vertical tool and turn proxy; these "
                "counts describe the sampled grid and branches. The study did "
                "not "
                "test a connecting route, physical seating or real actuator margin.</p>"
                + source(
                    "Placement study",
                    placement,
                    included_sources,
                ),
            ),
        ),
        "corrections": (
            "Where the lab changed course",
            "Each entry pairs an observed problem with the change it prompted "
            "and a record a reader can inspect.",
            ledger,
        ),
        "roadmap": (
            "What would move the lab forward?",
            "The first open decision belongs to the owner. Each pending step "
            "names the observation its evidence cell still needs.",
            owner_rail(included_sources),
        ),
        "trust": (
            "What does the evidence establish?",
            "The lab has simulation and software evidence. No powered session "
            "has produced a result, and deployment permission remains NONE.",
            trust
            + section("Reader status", "<p>2026-12-11 · Reader comprehension: not observed.</p>"),
        ),
    }
    for route, args in pages.items():
        (destination / f"{route}.html").write_text(page(route, *args))
    files = sorted(p for p in destination.rglob("*") if p.is_file() and p.name != "SHA256SUMS")
    (destination / "SHA256SUMS").write_text(
        "".join(f"{digest(p)}  {p.relative_to(destination)}\n" for p in files)
    )
