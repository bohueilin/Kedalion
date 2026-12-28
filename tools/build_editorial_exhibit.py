"""Compose the standalone story pages and package the existing offline inspection tools."""

import hashlib
import json
import re
import shutil
from html import escape
from pathlib import Path

import build_investor_page
from exhibit_copy import (
    CORRECTIONS,
    DECISIONS,
    HOME_CORRECTIONS,
    KEY,
    MODES,
    NOTES,
    OPENINGS,
    PRINCIPLES,
    STOPS,
    TRUST,
)

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "docs/design/prototype"
DESIGN = ROOT / "docs/plans/2026-11-03-manipulation-lab-design.md"
LEDGER = ROOT / "docs/plans/IMPLEMENTATION_NOTES.md"

STATE = ROOT / "docs/plans/CURRENT_STATE.md"
README = ROOT / "README.md"
PROTOCOL = ROOT / "docs/protocols"
ROUTES = dict(
    index="Home",
    findings="Findings",
    rig="Bench",
    how="Control",
    corrections="Corrections",
    roadmap="Roadmap",
    trust="Evidence",
    inspect="Inspect",
)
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
    return f'<a href="{route}">{escape(label)}</a>'


def frame(route):
    def current(key):
        return ' aria-current="page"' if key == route else ""

    if (
        "Evidence-ladder rung: sim-only; no powered hardware run yet" not in README.read_text()
        or "Owner Step 1 remains open" not in STATE.read_text()
    ):
        raise ValueError("Reconcile project status before building")
    links = "".join(
        f'<a href="{key}.html"{current(key)}>{name}</a>'
        for key, name in ROUTES.items()
        if key not in ("index", "inspect")
    )
    inspect = f'href="inspect.html"{current("inspect")}>Inspect</a>'
    return (
        '<a class="skip" href="#main">Skip to content</a>\n'
        '<header><div class="band"><div class="wrap" role="group" '
        'aria-label="Project status">\n'
        "<span>Sim-only</span><i></i><span>No arm powered</span><i></i>\n"
        '<a href="roadmap.html#step-1" aria-label="Step 1 open · Backup and '
        'restore">Step 1 open<b> · Backup and restore</b></a>\n'
        '</div></div><div class="wrap mast">\n'
        '<a class="brand" href="index.html" aria-label="Kedalion '
        f'home"{current("index")}>\n'
        '<svg viewBox="0 0 36 36" aria-hidden="true" fill="none" '
        'stroke="currentColor"\n'
        ' stroke-width="3.2" stroke-linecap="square"><path d="M2 18h5V8h6M7 '
        '18v10h6M34 18h-5V8h-6M29 18v10h-6"/></svg>Kedalion</a>\n'
        f'<nav class="desktop" aria-label="Exhibit">{links}<a {inspect}</nav>\n'
        f'<a class="mobile" {inspect}\n'
        '<details class="menu"><summary>Menu</summary><nav '
        f'aria-label="Exhibit">{links}</nav></details>\n'
        "</div></header>"
    )


def page(route, body):
    question, deck = OPENINGS[route]
    home = route == "index"
    if home:
        question = question.replace(
            " learn a handover?", " <span>learn <em>a handover?</em></span>"
        )
    myth = "<p>In Greek myth, Kedalion guided Orion toward the sunrise.</p>" if home else ""
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        '<meta http-equiv="Content-Security-Policy"\n'
        " content=\"default-src 'none'; style-src 'self'; base-uri 'none'; "
        "form-action 'none'\">\n"
        f'<title>{ROUTES[route]} · Kedalion</title><link rel="stylesheet" '
        'href="editorial.css">\n'
        f"</head><body>{frame(route)}\n"
        '<main id="main" tabindex="-1"><div '
        f'class="opening{" home" if home else ""}">\n'
        f'<h1>{question}</h1><p class="deck">{deck}</p></div>{body}</main>\n'
        "<footer><p>Kedalion · Local exhibit · No physical result · Simulation, "
        "fake-device, host-measured and software-test evidence</p>\n"
        '<nav aria-label="References"><a href="trust.html#check">How to check the '
        "evidence</a>\n"
        '<a href="SHA256SUMS">Build inventory</a><a '
        'href="corrections.html#lab-log">Lab log</a>\n'
        f'<a href="trust.html#credits">Credits</a></nav>{myth}</footer></body>'
        "</html>"
    )


def hash_view(value):
    if not re.fullmatch("[a-f0-9]{64}", value):
        raise ValueError("Expected a complete SHA-256 digest")
    return (
        f'<span class="label">{value[:12]}…{value[-4:]}</span>'
        '<details class="hash"><summary><span class="show">Show full digest</span>'
        f'<span class="hide">Hide full digest</span></summary><code>{value}</code></details>'
    )


def record(label, value, kind="original document", href=None):
    access = (
        link(
            href,
            "Included extract · separate bytes" if kind == "extract" else "Included document bytes",
        )
        if href
        else "Retained locally"
    )
    return (
        f'<div class="record"><b>{escape(label)}</b><p>{access}</p>'
        f"<p>SHA-256 · {kind}</p>{hash_view(value)}</div>"
    )


def source(body, key=""):
    anchor = f' id="source-{key}"' if key else ""
    return f'<details class="source"{anchor}><summary>Source and method</summary>{body}</details>'


def document(title, path):
    return record(title, digest(path))


def cell(label):
    return f"""<li class="cell"><h3>{label}</h3><span class="blank"></span>
<span class="empty"><svg viewBox="0 0 32 24" aria-hidden="true" stroke-width="1.5">
<path d="M1 22 13 2M10 22 22 2M19 22 31 2"/></svg>No physical result recorded.</span></li>"""


def ladder():
    names = (
        "Simulation only",
        "Simulation with domain randomization",
        "Simulation validated against real data",
        "Validated on the supervised bench",
    )
    return (
        '<ol class="ladder" id="ladder">'
        + "".join(
            f"<li>{name} <span>{'Not established' if i else 'Current'}</span></li>"
            for i, name in enumerate(names)
        )
        + "</ol>"
    )


def definitions(items):
    return (
        '<dl class="definition">'
        + "".join(f"<div><dt>{name}</dt><dd>{text}</dd></div>" for name, text in items)
        + "</dl>"
    )


def fork():
    return """<figure><figcaption class="label">Design schematic</figcaption>
<div class="fork"><b class="raw">Model proposal</b>
<div class="check"><b>Supervisor</b>Virtual cage, joint limits and step limits</div>
<div class="branch"><span><b></b>Issued goal</span><span>or</span>
<span><b class="bar"></b>Proposal withheld</span></div></div>
<figcaption>Design intent · exercised on fake devices</figcaption></figure>"""


def card_source(item, unit):
    key = item["id"]
    method = f"<h3>What was compared?</h3><p>{escape(item['question'])}</p>"
    method += f"<h3>How was it tested?</h3><p>{escape(item['method'])}</p>"
    method += f"<p>{unit}</p>"
    if key != "shutdown":
        method += f"<p>{escape(item['result'])}</p>"
    if key == "act":
        method += f"<p>{measurements(escape(item['interval']))}</p>"
    if key == "shutdown":
        method += "<p>The retained after-repair log does not record the command.</p>"
    for ref in item["sources"]:
        kind = "original report"
        if key == "shutdown":
            kind = "original protocol" if "protocol" in ref["label"] else "original test log"
        if key == "recorder" and "Retained recorder" in ref["label"]:
            kind = "original inventory"
        method += record(ref["label"], ref["sha256"], kind)
    name = "exhibit_evidence.json"
    return source(method + record("Notebook evidence", digest(SITE / name), "extract", name), key)


def measurements(text):
    """Keep measured units and counted groups together, including at narrow widths."""
    return re.sub(
        r"\b[\d,]+(?:\.\d+)? (?:of [\d,]+|× \d+|mm|ms|Hz|g)\b",
        r'<span class="quantity">\g<0></span>',
        text,
    )


def absent_frame_timing(held, cases):
    """The extract counts HOLD only; the shipped protocol puts the missing-frame FAULT at onset."""
    text = " ".join((PROTOCOL / "feed-fault-bench.md").read_text().split())
    enrolled = re.search(r"Each row represents all (\d+) enrolled onset ticks\.", text)
    if (
        held != cases
        or not enrolled
        or enrolled[1] != cases
        or "Missing current frames trigger a fault on the onset dispatch." not in text
        or "| Camera frame and timestamp absent | 0 | 0 | 0 |" not in text
    ):
        raise ValueError("Reconcile the missing-frame timing with its protocol")


def finding(cards, key, home=False):
    item = cards[key]
    data = item["result"]
    interval = item["interval"]
    title = item["title"]
    limit = item["limit"]
    destination = ""
    if key == "act":
        kind = "Sim-only · Image tracking · Learning on generated data"
        title = "Holding still beat every image policy tested"
        count, total, starts = re.findall(r"\d+", data)
        counted = f'<span class="count">{count} of {total}</span>'
        result = (
            f"On each of the same {starts} starts, {count} of {total} saved image policies "
            "tracked the target less closely than the receiving arm did by holding still."
            if home
            else f"{counted} frozen checkpoints tracked less closely than a stationary receiver "
            f"on each of the same {starts} starts."
        )
        limit = "The same starts were reused across conditions. No grasp was tested."
        error, level, lo, hi = re.findall(r"\d+(?:\.\d+)?", interval)
        interval = (
            f"For one checkpoint, mean excess error was {error} mm. The paired {level}% "
            f"bootstrap interval was {lo}–{hi} mm."
        )
        interval += ' <span class="muted">Full response, configured queue.</span>'
        unit = "The stationary comparison uses frozen RGB ACT policies."
        destination = "Read the tracking comparison"
    elif key == "codec":
        kind = "Sim-only · AV1 and one crop"
        title = "A clean image could fail after compression"
        groups, total, presentations = re.findall(r"\d+", data)
        result = (
            "The check expected images saved without loss. After AV1 compression and "
            f"decoding, it rejected images of correctly drawn cards in {groups} of {total} "
            f"start groups, covering {presentations} presentations."
            if home
            else f"After AV1 encoding and decoding, the lossless check rejected clean cards in "
            f"{groups} of {total} start groups, covering {presentations} presentations."
        )
        limit = "Other codecs, crops, cameras and classifiers need separate evidence."
        unit = "Sim-only · Learning on generated data"
        destination = "Read the image check"
    elif key == "faults":
        kind = "Fake devices · Software fixture · Fixed fault matrix"
        title = "A frozen picture could still look current"
        a, b, c, d = re.findall(r"\d+", data)
        if home:
            result = f"Absent frames triggered HOLD in {a} of {b} cases. "
        else:
            absent_frame_timing(a, b)
            result = (
                "When frames were missing, HOLD and FAULT occurred on the same tick in "
                f"{a} of {b} cases. "
            )
        result += f"Frozen picture content triggered HOLD in {c} of {d} cases."
        interval = "Exact counts for these cases."
        power = "It does not switch off motor power. " if home else ""
        limit = (
            f"HOLD keeps the current target with torque on. {power}A fresh signal can carry "
            "an old picture. Physical stopping distance was not measured."
        )
        unit = "Software fixture · Fixed fault matrix"
        destination = "Compare the two faults"
    elif key == "recorder":
        kind = "Fake devices · Shared Mac"
        first, second, qualified = re.findall(r"(\d+)/(\d+)", data)[:3]

        def counts(pair):
            return " of ".join(f"{int(n):,}" for n in pair)

        result = (
            f"On a shared Mac, forced fallback runs started {counts(first)} and {counts(second)} "
            f"slots. A candidate met both checks in {counts(qualified)} qualified runs."
        )
        limit = "The registered positive control was missing. The stock recorder stayed in place."
        unit = item["limit"]
    else:
        kind = item["scope"]
        result = data
        unit = "Interrupted-save cases before repair and checks after repair."
    info = f'<p class="kind">{kind}</p><h2>{escape(title)}</h2>'
    observation = f'<p class="result">{measurements(result)}</p>'
    bounds = f'<p class="limit">{escape(limit)}</p><p class="interval">{measurements(interval)}</p>'
    details = card_source(item, unit)
    if key == "act":
        content = info + f'<div class="lead">{observation}<div>{bounds}</div>{details}</div>'
    else:
        content = (
            f'<div class="compact"><div>{info}</div><div>{observation}{bounds}{details}</div></div>'
        )
    if home:
        content += link(f"findings.html#{key}", destination)
    elif key == "faults":
        content += link("corrections.html#camera", "Read the stopped-camera correction")
    elif key == "codec":
        content += link(
            "inspect.html#replay",
            "Replay an image-check decision · Sim-only · Learning on generated data",
        )
    return f'<article class="entry" id="{key}">{content}</article>'


CONTROL_DESCRIPTION = (
    "A model proposes an action. The supervisor checks it against the virtual cage, "
    "joint limits and step limits. Only the supervisor can issue a goal."
)


def home_page(cards, changes):
    from exhibit_plate import plate

    observations = "".join(finding(cards, key, True) for key in ("act", "codec", "faults"))
    scope_notes = source(document("Project scope", README) + document("Owner status", STATE))
    return plate() + (
        "\n"
        f'<section class="block"><h2>What the tests showed</h2>{observations}\n'
        '<a href="findings.html">All findings</a></section>\n'
        '<section class="block"><div class="split"><h2>What exists today</h2>\n'
        "<p>The evidence so far comes from simulation, fake devices, timing measured on the "
        "host computer, and software tests. No arm has been powered.</p></div></section>\n"
        '<section class="block"><ul '
        f'class="goals">{cell("Physical handover")}</ul>\n'
        "<p>There is no admitted demonstration dataset, no checkpoint trained on "
        "demonstrations and no physical evaluation outcome.</p>\n"
        '<a href="rig.html#milestones">See the task criteria</a></section>\n'
        '<section class="block split"><div class="stack"><h2>Who can issue a '
        "motor goal?</h2>\n"
        f"<p>{CONTROL_DESCRIPTION}</p>\n"
        '<p>A human authorizes a session separately.</p><div class="actions">\n'
        '<a href="inspect.html#queue">Follow a stopped-camera decision · Fake '
        "devices</a>\n"
        f'<a href="how.html">How control works</a></div></div>{fork()}</section>\n'
        '<section class="block pair"><h2>Could another analyst reconstruct the '
        f"result?</h2>{ladder()}\n"
        "<div><p>Start with a claim, check what was counted, then compare the "
        "stored evidence with the recorded digest. A match does not identify the "
        "author or grant permission.</p>\n"
        '<div class="actions"><a href="inspect.html#trace">Trace a claim · '
        "Digests of local reports</a>\n"
        '<a href="trust.html#ladder">What the evidence establishes</a></div></div>'
        "</section>\n"
        f'<section class="block"><h2>What changed</h2>{changes}<a '
        'href="corrections.html#lab-log">Lab log</a></section>\n'
        '<section class="block split"><h2>What has to happen next?</h2><div>\n'
        "<p>Step 1 is open. The owner needs to name the archive that holds the "
        "preparation worksheets and evidence, choose an independent backup "
        "destination, complete and log the backup, then verify a restore. "
        "Authorizing a session is a separate decision.</p>\n"
        '<a href="roadmap.html#step-1">See the roadmap</a>\n'
        f"{scope_notes}</div></section>"
    )


def geometry(card):
    starts, teacher, held, low, high = re.findall(r"\d+(?:\.\d+)?", card["result"])

    def lane(name, value, shape):
        return (
            f'<tr><th scope="row">{name}</th>\n'
            '<td class="lane" aria-hidden="true"><svg><line x1="0" x2="100%" y1="8" '
            'y2="8" stroke="var(--guide)"/>\n'
            f'{shape}</svg></td><td class="value">{value} mm</td></tr>'
        )

    def x(v):
        return f"{100 * float(v) / float(high):.6f}%"

    dot = f'<circle cx="{x(teacher)}" cy="8" r="5" fill="currentColor"/>'
    square = (
        f'<rect x="{x(held)}" y="3" width="10" height="10" fill="var(--paper)" '
        'stroke="currentColor" stroke-width="2" transform="translate(-5)"/>'
    )
    bracket = (
        f'<g stroke="currentColor" stroke-width="2"><line x1="{x(low)}" x2="100%" '
        'y1="8" y2="8"/>\n'
        f'<line x1="{x(low)}" x2="{x(low)}" y1="2" y2="14"/>\n'
        '<line x1="100%" x2="100%" y1="2" y2="14"/></g>'
    )
    rows = lane("Teacher with known geometry", teacher, dot)
    rows += lane("Stationary receiver", held, square)
    rows += lane("Learned image policies", f"{low}–{high}", bracket)
    return (
        '<article class="entry stack" id="geometry">\n'
        '<p class="kind">Sim-only · Free-space motion</p><h2>The geometry teacher '
        "tracked more closely</h2>\n"
        "<p>Full kinematic response · Broad residual ACT policies</p>\n"
        f'<table class="geometry"><caption>Mean tracking error over {starts} '
        "starts. Lower is closer.</caption>\n"
        f"<tbody>{rows}</tbody></table>\n"
        "<p>The bracket shows the range of mean errors across training seeds.</p>\n"
        f'<p class="interval">{measurements(card["interval"])}</p>\n'
        '<p class="limit">The teacher used known model geometry. Contact and '
        "handover were outside this test.</p>\n"
        f"{card_source(card, 'Sim-only · Free-space motion')}</article>"
    )


def extra_findings():
    placement = PROTOCOL / "task1-placement-study.md"
    text = placement.read_text()
    dock = text.split("## Results\n\n", 1)[1].split(" The table", 1)[0]
    terminal = re.search(r"All \d+ cooperative handover terminals.*?\.", text)[0]
    count, positions, mass = re.search(
        r"(\w+) of (\d+) discrete dock centers .*? (\d+) g load", dock
    ).groups()
    passed = {"Five": "5", "Four": "4"}.get(count, count)
    n = re.search(r"All (\d+)", terminal)[1]
    limits = "No route, seating or real actuator margin was tested."
    load = f"{mass} g load"
    quoted = escape(dock).replace(load, f'<span class="quantity">{load}</span>')
    method = (
        f"<h3>What was compared?</h3><p>{quoted} {escape(terminal)}</p>"
        "<h3>How was it tested?</h3><p>The finite solver used a vertical tool and turn proxy.</p>"
    )
    timing = STATE.read_text().split("## December 1 · native timing and startup cleanup", 1)[1]
    images, chunks, budget = re.search(
        (
            r"three generated (\d+ × \d+) images.\s+All (\d+) requested chunks "
            r"returned within the ([\d.]+) ms"
        ),
        timing,
    ).groups()
    details = (
        "<h3>What was compared?</h3><p>Requested chunks and the turnaround budget.</p>"
        "<h3>How was it tested?</h3><p>The untrained ACT fixture ran on the host. "
        "These are exact counts for this workload.</p>"
    )
    host_source = source(
        details + document("December 1 · native timing and startup cleanup", STATE), "host"
    )
    return (
        '<article class="entry stack" id="placement">\n'
        '<p class="kind">Sim-only · Deterministic simulation</p><h2>Sim-only '
        "placement in the deterministic model</h2>\n"
        f'<p>In a deterministic simulation, <span class="quantity">{passed} of '
        f"{positions}</span> dock positions passed geometry and <span "
        f'class="quantity">{mass} g</span> load checks. All {n} inherited handover '
        "endpoints violated the modeled cage. For handover, that placement "
        "study checked only the inherited endpoints.</p>\n"
        f'<p class="limit">{limits}</p><p class="interval">Exact counts for the '
        "sampled model grid and inherited endpoints.</p>\n"
        f"{source(method + document('Placement study', placement), 'placement')}</article>\n"
        '<article class="entry stack" id="host"><p class="kind">Measured on the '
        "host</p>\n"
        "<h2>Action chunk timing</h2>\n"
        f"<p>On the M4 Pro on 1 December, all {chunks} requested action chunks "
        f'returned within the <span class="quantity">{budget} ms</span> budget, '
        "using an untrained fixture and three generated <span "
        f'class="quantity">{images}</span> images.</p>\n'
        "<p>The operating system was updated later and the measurement has not "
        "been repeated.</p>\n"
        '<p class="limit">Camera, serial and physical timing remain '
        "unmeasured.</p>\n"
        f"{host_source}</article>" + reach_finding()
    )


def reach_finding():
    """The headline, counts and limits follow the public study summary."""
    reach = PROTOCOL / "arm-reach-study.md"
    text = reach.read_text()
    result = text.split("## Results\n\n", 1)[1].split("\n", 1)[0]
    limit = text.split("## Limits\n\n", 1)[1].split("\n", 1)[0]
    digests = dict(re.findall(r"(Study inventory|Study report) SHA-256: `([a-f0-9]{64})`", text))
    if (
        not text.startswith("# Arm reach study\n\n**Sim-only.**")
        or not re.fullmatch(
            r"8 of 16 cases passed the grip check, all at the jaw tips\. .* 1,600 solver "
            r"starts yielded 444 shared poses .* Of 80 route attempts, four produced complete "
            r"six-step candidates\. .* replayed three under the per-case limit and confirmed "
            r"none\.",
            result,
        )
        or not re.fullmatch(
            r"The replay check could not confirm the required jaw closing .* leave route "
            r"feasibility open\. .* no forbidden collision at recorded positions\. Clearance "
            r"between positions remained unresolved\. No grasp stability, force or load "
            r"transfer was tested\.",
            limit,
        )
        or len(digests) != 2
    ):
        raise ValueError("Reconcile the arm reach finding with its study summary")
    method = (
        "<h3>What was compared?</h3><p>Sixteen enrolled cases: eight grip arrangements, each "
        "with either arm as donor. For each eligible case, shared poses and joint-space "
        "routes for a six-step handover.</p>"
        "<h3>How was it tested?</h3><p>One program searched. A second program replayed "
        "complete candidates and had to bound the clearance between successive recorded "
        "positions.</p>"
    )
    name = "sources/arm-reach-study.md.txt"
    records = record("Arm reach study · public summary", digest(reach), "public summary", name)
    records += record("Study inventory · private records", digests["Study inventory"], "inventory")
    records += record("Study report · private", digests["Study report"], "original report")
    return (
        '\n<article class="entry stack" id="reach">\n'
        '<p class="kind">Sim-only · Kinematics and geometry</p>'
        "<h2>The simulation found shared poses for both arms. No full route was "
        "confirmed.</h2>\n"
        f"<p>{measurements(escape(result))}</p>\n"
        f'<p class="limit">{escape(limit)}</p><p class="interval">Exact counts over a '
        "fixed list of cases.</p>\n"
        f"{source(method + records, 'reach')}</article>"
    )


def findings(cards):
    return (
        finding(cards, "act")
        + geometry(cards["geometry"])
        + "".join(finding(cards, k) for k in ("codec", "faults", "recorder", "shutdown"))
        + extra_findings()
    )


def readers():
    return """<section class="block"><h2>Reader status</h2>
<p>No human reader has tested this website.</p><p>Reader sessions · not observed</p></section>"""


def changes(receipts, home=False):
    dates = {
        title: f"2026-{month}-{int(day):02d}"
        for name, day, title in re.findall(
            r"^## (December|November) (\d+) (?:· )?(.+)$", STATE.read_text(), re.M
        )
        for month in ["12" if name == "December" else "11"]
    }
    log_dates = [dates[title] for title in NOTES]
    dated = dict(
        zip(
            CORRECTIONS,
            [log_dates[0], receipts["correction_date"], log_dates[2], log_dates[4], log_dates[5]],
            strict=True,
        )
    )
    documents = {
        "recorder": ("Recorder decision and status correction", STATE),
        "shutdown": ("Shutdown confirmation", PROTOCOL / "shutdown-confirmation.md"),
        "pacing": ("Controlled recorder comparison", PROTOCOL / "recorder-controlled-repeat.md"),
        "camera": ("Feed fault comparison", PROTOCOL / "feed-fault-bench.md"),
        "cleanup": ("Shutdown confirmation", PROTOCOL / "shutdown-confirmation.md"),
    }
    targets = {
        "recorder": "findings.html#recorder",
        "shutdown": "findings.html#shutdown",
        "pacing": "findings.html#recorder",
        "camera": "inspect.html#queue",
        "cleanup": "findings.html#shutdown",
    }
    entries = []
    keys = sorted(dated, key=lambda k: (-int(dated[k].replace("-", "")), k))
    for key in keys[:2] if home else keys:
        copy = HOME_CORRECTIONS.get(key, CORRECTIONS[key]) if home else CORRECTIONS[key]
        title, kind, before, change, limit = copy
        tag = "h3" if home else "h2"
        label = "Read the finding"
        if key == "camera":
            label = "Compare stopped-camera timing on fake devices"
        observation = link(targets[key], label)
        original = ""
        if key == "recorder":
            date = receipts["recorder_decision_date"]
            original = f"<p>Original decision · <time>{date}</time></p>"
        if home:
            evidence = link(f"corrections.html#{key}", "Read the correction")
        else:
            evidence = observation + source(
                document(*documents[key]) + document("Dated working notes", STATE)
                if key != "recorder"
                else document(*documents[key])
            )
        evidence = ("<br>" if key == "camera" and not home else " · ") + evidence
        entries.append(f"""<article class="note" id="{key}">
<time datetime="{dated[key]}">{dated[key]}</time><div><{tag}>{title}</{tag}>{original}
<p class="kind">{kind}</p><p><b>Before</b> · {before}</p><p><b>Change</b> · {change}</p>
<div><b>Evidence</b>{evidence}</div><p class="limit">Still open · {limit}</p></div></article>""")
    if home:
        return "".join(entries)
    notes = []
    for date, summary in zip(log_dates, NOTES.values(), strict=True):
        notes.append(
            f'<article class="note"><time datetime="{date}">{date}</time>\n'
            f"<div><b>Working note</b><p>{summary}</p></div></article>"
        )
    return (
        "".join(entries) + '<section class="block" id="lab-log"><h2>Lab log</h2>'
        "<p>Only linked evidence supports a finding.</p>"
        + "".join(notes)
        + source(document("Dated working notes", STATE))
        + "</section>"
        + readers()
    )


def bench():
    from exhibit_plate import plate

    key = "".join(
        f"<li><b>{i}</b><div>{name}<span>{detail}</span></div></li>"
        for i, (name, detail) in enumerate(KEY, 1)
    )
    stages = (
        "Grasp the replica",
        "Pass it to the receiver",
        "Seat it within ±15° of the mark",
        "Turn it past the mark",
    )
    goals = "".join(cell(name) for name in stages)
    model = re.search(r"two (SO-ARM\d+) leader-follower pairs", README.read_text())[1]
    design = DESIGN.read_text()
    servos = re.search(r"six (STS\d+) per arm", design)[1]
    reach = re.search(r"Reach \| (\d+ mm) shoulder-lift axis", design)[1]
    bench_source = source(
        document("Project description", README) + document("Planned bench design", DESIGN)
    )
    return plate(True) + (
        "\n"
        f'<ol class="key">{key}</ol>\n'
        '<section class="block" id="milestones"><h2>The physical task</h2>\n'
        "<p>A portafilter is the handled basket of an espresso machine.</p>\n"
        "<p>Planned replica mass · at most 120 g</p>\n"
        "<p>All milestones must occur in the same timed attempt.</p>\n"
        f'<ol class="goals">{goals}</ol>\n'
        f"{source(document('Task rubric', PROTOCOL / 'task1-milestones.md'))}</section>\n"
        '<section class="block"><h2>Planned rig</h2>\n'
        f"<p>{model} leader–follower pairs will share a tabletop. Each leader will "
        "capture the demonstrator’s motion. The donor follower will carry the "
        "replica to the receiver, which will seat and rotate it at the marked "
        "dock.</p>\n"
        "<table><caption>What is planned for the bench?</caption>\n"
        '<thead><tr><th scope="col">Design intent · From documentation or the '
        'model</th><th scope="col">Source</th></tr></thead>\n'
        f'<tbody><tr><th scope="row">Two {model} leader–follower pairs</th>'
        "<td>Project description</td></tr>\n"
        f'<tr><th scope="row">Six {servos} servos per arm</th><td>Bench design · '
        "Arm</td></tr>\n"
        f'<tr><th scope="row">{reach} from the shoulder-lift axis to the gripper '
        "frame · Model upper bound</th><td>Bench design · Reach</td></tr>\n"
        f'<tr><th scope="row">{clock()} · Soft real-time</th><td>Control '
        "architecture</td></tr></tbody></table>\n"
        '<p class="limit">No dimensions have been measured on a built arm.</p>\n'
        f"{bench_source}\n"
        '<a href="how.html">Who controls the followers?</a></section>'
    )


def clock():
    return re.search(r"(\d+ Hz) actuation clock", DESIGN.read_text())[1]


def control():
    stop_source = source(document("Shutdown confirmation", PROTOCOL / "shutdown-confirmation.md"))
    return (
        '<section class="block split"><div class="stack"><h2>Model proposal or '
        "issued goal?</h2>\n"
        f"<p>{CONTROL_DESCRIPTION}</p>\n"
        f"<p>A human authorizes a session separately.</p></div>{fork()}</section>\n"
        '<section class="block split"><h2>Who '
        f"decides?</h2>{definitions(PRINCIPLES)}</section>\n"
        '<section class="block split"><h2>One control tick</h2><div>\n'
        "<p>The planned control loop is soft real-time.</p>\n"
        f'<p>At the designed <span class="quantity">{clock()}</span> actuation '
        "clock the supervisor reads observations, checks liveness, selects a "
        "target and records the issued command. Policy inference runs off this "
        "clock.</p>\n"
        f"{source(document('Control architecture', DESIGN))}</div></section>\n"
        '<section class="block split"><div class="stack"><h2>Three modes</h2>\n'
        "<p>ACT, short for Action Chunking with Transformers, predicts a short "
        "sequence of actions at a time. The plan is to train it on human "
        f"demonstrations using LeRobot.</p></div>{definitions(MODES)}</section>\n"
        '<section class="block split"><div class="stack"><h2>Three distinct stop '
        "actions</h2>\n"
        '<p class="kind">Design intent</p><p>The watchdog can only reduce what '
        "the system may do.</p></div>\n"
        f"<div>{definitions(STOPS)}{stop_source}</div></section>\n"
        '<section class="block"><h2>Session authorization</h2><p>A person '
        "authorizes one session for one task and checkpoint.</p>\n"
        '<div class="actions"><a href="rig.html">See the planned bench</a>\n'
        '<a href="inspect.html#queue">Follow a stopped-camera decision · Fake '
        "devices</a></div></section>"
    )


def roadmap():
    steps = re.findall(r"^(\d+)\. \*\*(.+?)\.\*\*", LEDGER.read_text(), re.M)
    if [int(n) for n, _ in steps] != list(range(1, len(OBSERVATIONS) + 1)):
        raise ValueError("Owner procedure numbers or observation count changed")
    rows = []
    for (i, label), observation in zip(steps, OBSERVATIONS, strict=True):
        state = "Open" if i == "1" else "Pending"
        extra = ""
        if i == "1":
            extra = (
                "<ul><li>Name the archive.</li><li>Name an independent backup "
                "destination.</li>\n"
                "<li>Complete and log the backup.</li><li>Verify a restore.</li></ul>"
            )
        elif i == "41":
            extra = "<p>Promotion here is the verdict issued before any evaluation rollout.</p>"
        title = escape(label.split(" — ")[0])
        target = ' id="step-1"' if i == "1" else ""
        step = "Step 1 · Open" if i == "1" else f"Step {i}"
        rows.append(f"""<li class="owner-step"><span class="label">{step}</span>
<div><h3{target}>{title}</h3><small>{state} · No result recorded</small></div>
<p class="kind">Observation needed</p><p>{escape(observation)}</p>{extra}</li>""")
    groups = (
        ("Environment", 2, 3),
        ("Cameras and electronics", 4, 10),
        ("First power and Week 0", 11, 14),
        ("Calibration and limits", 15, 25),
        ("Fault commissioning", 26, 29),
        ("Pilot and dataset", 30, 37),
        ("Training and evaluation", 38, 44),
    )
    more = ""
    for name, a, b in groups:
        slug = name.lower().replace(" ", "-")
        more += f"""<details class="group" id="{slug}"><summary>{name} · {a}–{b}</summary>
<ol class="steps" start="{a}">{"".join(rows[a - 1 : b])}</ol></details>"""
    return (
        f'<section class="block"><h2>{len(steps)} owner steps</h2>\n'
        f'<ol class="steps">{rows[0]}</ol><p>First power requires separate '
        "authorization.</p>\n"
        f'{more}<details class="source"><summary>Source and method</summary>\n'
        "<p>IMPLEMENTATION_NOTES.md · Retained locally; document bytes omitted "
        "from this edition. SHA-256 of the full document</p>\n"
        f"<code>{digest(LEDGER)}</code></details></section>"
    )


def evidence():
    fields = dict(re.findall(r"^\| ([a-z_]+) \| (.+?) \|$", README.read_text(), re.M))
    if fields.keys() != TRUST.keys():
        raise ValueError("Trust vocabulary changed")
    rows = ""
    for key, (question, meaning) in TRUST.items():
        values = fields[key].split(" (")[0]
        rows += (
            f'<tr><th scope="row">{question}</th><td><code>{key}</code></td><td>'
            f"<code>{escape(values)}</code></td><td>{meaning}</td></tr>"
        )
    promotion_source = source(
        document("Promotion and post-session checks", ROOT / "configs/gates/promotion.yaml")
    )
    return (
        f'<section class="block pair"><h2>The evidence ladder</h2>{ladder()}\n'
        "<div><p>Deployment permission · NONE</p><p>A match does not identify the "
        "author or grant permission.</p></div></section>\n"
        '<section class="block split"><h2>Who can authorize a session?</h2>'
        f"<div>{definitions(DECISIONS)}\n"
        f"{promotion_source}</div></section>\n"
        '<section class="block"><h2>What a bundle can establish</h2>\n'
        "<p>These fields describe the vocabulary. A verdict cannot authorize a "
        "session.</p>\n"
        '<table class="fields"><caption>What the fields mean</caption><thead><tr>'
        '<th scope="col">Question</th>\n'
        '<th scope="col">Field</th><th scope="col">Allowed values</th><th '
        'scope="col">Interpretation</th></tr></thead>\n'
        f"<tbody>{rows}</tbody>"
        f"</table>{source(document('Trust states', README))}</section>\n"
        '<section class="block split" id="check"><h2>How to check the '
        "evidence</h2><div>\n"
        "<p>To check an included file, compute its SHA-256 digest and compare all "
        "64 characters with its entry in the build inventory.</p>\n"
        "<p>The offline builder packages registered evidence, original schematics "
        "and the existing replay. Each evidence card names its source. Inspect "
        "checks its embedded data locally before drawing interactive curves.</p>\n"
        '<div class="actions"><a href="SHA256SUMS">Build inventory</a>\n'
        '<a href="inspect.html#trace">Trace a claim · Digests of local reports</a>'
        "</div></div></section>\n"
        f'{readers()}<section class="block" id="credits"><h2>Credits</h2>\n'
        "<p>The design draws on ALOHA and ACT, UMI and Diffusion Policy, LeRobot, "
        "the SO-ARM100/101 design and MuJoCo Menagerie models.</p>\n"
        f"{source(document('Project lineage', DESIGN))}</section>"
    )


def build(destination, generate, study, queue, stages):
    evidence_path = SITE / "exhibit_evidence.json"
    if digest(evidence_path) != "2339833b02a703d5e376f7837a24da64da7d2890405cd6dce9f9c25fa57ba652":
        raise ValueError("Notebook projection digest differs")
    receipts = json.loads(evidence_path.read_text())
    cards = {item["id"]: item for item in receipts["cards"]}
    destination.mkdir(parents=True, exist_ok=True)
    inspect = destination / "inspect.html"
    generate(study, inspect, queue, inspect_page=lambda body: page("inspect", body))
    body = inspect.read_text()
    assets = destination / "sources"
    assets.mkdir(exist_ok=True)
    for href in sorted(set(re.findall(r'href="(\.\./[^"]+)"', body))):
        path = (SITE / href).resolve()
        path.relative_to(ROOT)
        filename = path.name + ".txt" if path.suffix in {".py", ".md"} else path.name
        shutil.copyfile(path, assets / filename)
        body = body.replace(f'href="{href}"', f'href="sources/{filename}"')
    inspect.write_text(body)
    shutil.copyfile(PROTOCOL / "arm-reach-study.md", assets / "arm-reach-study.md.txt")
    for name in ("editorial.css", "replay.js", "exhibit_evidence.json"):
        shutil.copyfile(SITE / name, destination / name)
    shutil.copyfile(SITE / "inspect.css", destination / "site.css")
    shutil.copyfile(study, destination / "study.json")
    shutil.copyfile(queue, destination / "queue.json")
    pages = {
        "index": home_page(cards, changes(receipts, True)),
        "rig": bench(),
        "how": control(),
        "findings": findings(cards),
        "corrections": changes(receipts),
        "roadmap": roadmap(),
        "trust": evidence(),
    }
    for route, content in pages.items():
        (destination / f"{route}.html").write_text(page(route, content))
    build_investor_page.build(destination)
    files = sorted(p for p in destination.rglob("*") if p.is_file() and p.name != "SHA256SUMS")
    (destination / "SHA256SUMS").write_text(
        "".join(f"{digest(p)}  {p.relative_to(destination)}\n" for p in files)
    )
