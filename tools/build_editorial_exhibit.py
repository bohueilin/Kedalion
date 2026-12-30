"""Compose the standalone story pages and package the existing offline inspection tools."""

import base64
import hashlib
import json
import math
import re
import shutil
from html import escape
from pathlib import Path

from exhibit_copy import (
    CORRECTIONS,
    DECISIONS,
    FINDINGS,
    KEY,
    MODES,
    NOTES,
    OPENINGS,
    PLAIN_CORRECTIONS,
    PRINCIPLES,
    STEPS,
    STOPS,
    TRUST,
)

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "docs/design/prototype"
DESIGN = ROOT / "docs/plans/2026-11-03-manipulation-lab-design.md"
LEDGER = ROOT / "docs/plans/IMPLEMENTATION_NOTES.md"

STATE = ROOT / "docs/plans/CURRENT_STATE.md"
README = ROOT / "README.md"
BOUNDARY = ROOT / "docs/trust-boundary.md"
PROTOCOL = ROOT / "docs/protocols"
LIVE = "https://bohueilin.github.io/Kedalion/"
CODE = "https://github.com/bohueilin/Kedalion"
BRANCH = "trace-20261216-local"
WRITE = "https://www.linkedin.com/in/bohueilin"
EMAIL = "bohueilin@originphysicalai.com"
ROUTES = dict(
    index="Home",
    findings="Findings",
    how="How it works",
    rig="Bench",
    roadmap="Roadmap",
    corrections="Corrections",
    trust="Evidence",
    inspect="Replay a decision",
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
Frozen warning level and the measured gap between the grippers.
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


def fill(name, values):
    """Fill a page template. A slot without a value, or a value without a slot, stops the build."""
    html = (SITE / f"{name}.html.in").read_text()
    if set(re.findall(r"{{([A-Z_]+)}}", html)) != set(values):
        raise ValueError(f"The slots in {name}.html.in do not match their values")
    for slot, value in values.items():
        html = html.replace("{{" + slot + "}}", str(value))
    return html


def words(route):
    return dict(zip(("TITLE", "DECK"), OPENINGS[route], strict=True))


DAY = ("how", "rig", "corrections")  # Pages that open in daylight.


def frame(route):
    if (
        "Evidence-ladder rung: sim-only; no powered hardware run yet" not in README.read_text()
        or "Owner Step 1 remains open" not in STATE.read_text()
    ):
        raise ValueError("Reconcile project status before building")

    def current(key):
        return ' aria-current="page"' if key == route else ""

    links = "".join(
        f'<a href="{key}.html"{current(key)}>{name}</a>'
        for key, name in ROUTES.items()
        if key not in ("index", "inspect")
    )
    return f"""<a class="skip" href="#main">Skip to content</a>
<header class="top{" day" if route in DAY else ""}">
<a class="brand" href="index.html"{current("index")}>
<svg viewBox="0 0 36 36" aria-hidden="true"><path d="{HANDS}"/></svg>Kedalion</a>
<p class="who">a personal robotics lab by Bo-Huei Lin</p>
<nav aria-label="Pages">{links}</nav>
<a class="talk" href="#talk">Talk to me</a>
<details class="menu"><summary><span>Menu</span><span>Close</span></summary>
<nav aria-label="Pages">{links}</nav></details>
</header>"""


HANDS = "M12 6H6v9L2 18l4 3v9h6M24 6h6v9l4 3-4 3v9h-6"


# An inner page starts its reader's message with a doubt about that page.
DOUBTS = dict(
    findings="I don’t believe one of these results.",
    how="I would decide when to let go another way.",
    rig="I would build the bench differently.",
    roadmap="I would test something else before step 11.",
    corrections="I found another mistake.",
    trust="One of the files did not match.",
    inspect="I would have stopped that arm sooner.",
)


def offer(route):
    """The end of every page. The investor page asks its reader's own question first."""
    question = "If you back robotics teams, what would you need to see before you said “it worked”?"
    lines = ["I back robotics teams."]
    if route != "investors":
        question = (
            "If you build grippers, what does a real hold look like in your data? If you run a lab "
            "or back robotics teams, what would you need to see before you said “it worked”?"
        )
        lines = [
            "A robot told me it was done, and it was not.",
            "I build grippers.",
            "I run a robotics lab.",
            "I back robotics teams.",
            "I don’t work with robots. I’m just curious.",
        ]
    lines.append("Please tell me when the first arm is powered.")
    if route in DOUBTS:
        lines.insert(0, DOUBTS[route])
    else:
        lines.append("I think something here is wrong.")
    if route == "investors":  # The reader finishes this one, so nothing may follow it.
        lines.append("Before I said “it worked”, I would need to see…")
    buttons = "".join(
        f'<li><button type="button" aria-pressed="false">{line}</button></li>' for line in lines
    )
    return f"""<section class="talk-to" aria-labelledby="talk">
<div class="words">
<h2 id="talk">Tell me about a time a robot said it was done, and it&nbsp;wasn’t</h2>
<p>I’m <span class="whole">Bo-Huei Lin</span>, in Sunnyvale, California. {question}</p></div>
<div class="reach"><canvas class="full" data-draw="offer" aria-hidden="true"></canvas>
<div class="card" id="card"><div>
<p><b>Bo-Huei Lin</b>Kedalion, a personal robotics lab</p><address>{EMAIL}</address>
<div class="ways"><a class="button" href="mailto:{EMAIL}">Email me</a>
<a class="button" href="{WRITE}">LinkedIn</a></div></div></div></div>
<p class="hint">Take the card. <span class="needs-js">The hand lets go when you have it.</span> Not
connected on LinkedIn? Send an email, or a connection request with a short note. My code is on
<a href="{CODE}">GitHub</a>.</p>
<div class="needs-js" id="lines"><h3>Press any that fit, and they start your message.</h3>
<ul>{buttons}</ul><p class="sr" id="said" role="status"></p>
<div id="draft" hidden><p id="letter" tabindex="-1"></p><div><a class="button" id="mail">Email these
words</a><button class="quiet" id="copy" type="button">Copy these words</button>
<p id="copied" role="status"></p></div></div>
<p class="limit">Nothing is sent until you finish and send it yourself, by email or on
LinkedIn.</p></div></section>"""


FOOTER = f"""<p class="myth">The giant Orion is blinded. He lifts young Kedalion onto his
shoulders, and Kedalion guides him toward the sunrise.</p>
<p>The name comes from this Greek myth: a strong body that can’t see, steered by one who can.</p>
<nav aria-label="All pages">
{"".join(f'<a href="{key}.html">{name}</a>' for key, name in ROUTES.items())}
<a href="trust.html#credits">Credits</a><a href="{CODE}">Code</a></nav>
<p class="small">A personal lab, with no physical result yet. The evidence comes from simulation,
software stand-ins, software tests and timing on one computer. Nothing here is permission to deploy.
The code hasn’t been cleared for a real robot. It is open under Apache-2.0.</p>"""
GIANT = (
    '<canvas class="full" data-draw="giant" role="img" aria-label="At first light, a small robot '
    'arm stands on the shoulder of a big one. Both reach the same way."></canvas>'
    '<p class="drawn needs-js">A drawing of the story, not of the bench.</p>'
)


# The fade between pages. Chrome can decide on it before the stylesheet has come, so this one rule
# stands in the page itself.
FADE = "@media(prefers-reduced-motion:no-preference){@view-transition{navigation:auto}}"


def policy(route):
    """Nothing loads from another site. Only the page that checks the files may fetch them."""
    fade = base64.b64encode(hashlib.sha256(FADE.encode()).digest()).decode()
    return (
        f"default-src 'none'; script-src 'self'; style-src 'self' 'sha256-{fade}'; "
        f"font-src 'self'; img-src 'self'{' data:' if route == 'inspect' else ''}; "
        f"connect-src '{'self' if route == 'trust' else 'none'}'; "
        "base-uri 'none'; form-action 'none'"
    )


PICTURES = {
    "findings": "holes",
    "corrections": "dropped",
    "roadmap": "rest",
    "inspect": "lamp",
    "investors": "close",
    "404": "empty",
}


def opening(route, extra):
    """One picture with the headline over it. Corrections are told by day, the rest by night."""
    question, deck = OPENINGS[route]
    picture = f'<canvas class="full" data-draw="{PICTURES[route]}" aria-hidden="true"></canvas>'
    kind = "scene open day" if route == "corrections" else "scene open"
    first = '<p class="more"><a href="index.html">Try it first: one camera, one button</a></p>'
    return (
        f'<section class="{kind}">{picture}<div class="say"><h1>{question}</h1>'
        f'<p class="deck">{deck}</p><p class="state">No physical result. No arm has been powered.'
        f"</p>{first if route == 'investors' else ''}</div></section>{extra}"
    )


TITLES = {
    "index": "Kedalion · When can the first hand let go?",
    "findings": "Findings · Kedalion",
    "how": "How it works · Kedalion",
    "rig": "The planned bench · Kedalion",
    "roadmap": "Roadmap · Kedalion",
    "corrections": "Corrections · Kedalion",
    "trust": "Evidence · Kedalion",
    "inspect": "Replay a decision · Kedalion",
    "investors": "Did the robot really do it? · Kedalion",
    "404": "Page not found · Kedalion",
}


def page(route, body, extra=""):
    question, deck = OPENINGS[route]
    about = re.sub(r"<[^>]+>", "", deck)
    address = LIVE + ("" if route == "index" else f"{route}.html")
    start = "" if route in ("index", "rig", "how", "trust") else opening(route, extra)
    card, shown = CARDS.get(route, CARDS["index"])
    order = list(ROUTES)
    after = order[order.index(route) + 1] if route in order[1:-1] else None
    onward = (
        f'<nav class="next" aria-label="Next page"><a href="{after}.html"><span>Next</span>'
        f"{OPENINGS[after][0]}</a></nav>"
        if after
        else ""
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{policy(route)}">
<title>{TITLES[route]}</title><meta name="description" content="{escape(about)}">
<meta property="og:title" content="{escape(question)}"><meta property="og:type" content="website">
<meta property="og:description" content="{escape(about)}">
<meta property="og:url" content="{address}"><link rel="canonical" href="{address}">
<meta property="og:image" content="{LIVE}{card}">
<meta property="og:image:alt" content="{shown}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="{"#dfe8e3" if route in DAY else "#06151b"}">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="preload" href="fonts/NationalPark-Regular.woff" as="font" type="font/woff" crossorigin>
<style>{FADE}</style><link rel="stylesheet" href="editorial.css">
<noscript class="plain"><link rel="stylesheet" href="plain.css"></noscript>
<script src="parts.js" defer></script><script src="stage.js" defer></script>
<script src="site.js" defer></script></head>
<body>{frame(route)}
<main id="main" tabindex="-1">{start}{body}{onward}{offer(route)}</main>
<footer>{GIANT if route == "index" else ""}{FOOTER}</footer></body></html>
"""


CARDS = {  # The picture a shared link shows.
    "index": (
        "card.jpg",
        "Drawing. Two robot arms at night. One holds a metal basket and the other looks as if it "
        "has closed on the red handle, under the words: When can the first hand let go?",
    ),
    "investors": (
        "card-investors.jpg",
        "Drawing. A robot hand holds a metal basket by its red handle before sunrise, beside the "
        "words: Did the robot really do it?",
    ),
}


def hash_view(value):
    if not re.fullmatch("[a-f0-9]{64}", value):
        raise ValueError("Expected a complete SHA-256 digest")
    return (
        f'<span class="label">{value[:12]}…{value[-4:]}</span>'
        '<details class="hash"><summary><span class="show">Show full digest</span>'
        f'<span class="hide">Hide full digest</span><span class="sr"> {value[:6]}</span></summary>'
        f"<code>{value}</code></details>"
    )


def record(label, value, kind="original document", href=None):
    access = "Kept private"
    if href:
        action = "Read it on GitHub" if href.startswith(CODE) else "Included document bytes"
        if kind == "extract":
            action = "Included extract · separate bytes"
        access = f'<a href="{href}">{action}<span class="sr">: {escape(label)}</span></a>'
    return (
        f'<div class="record"><b>{escape(label)}</b><p>{access}</p>'
        f"<p>SHA-256 · {kind}</p>{hash_view(value)}</div>"
    )


def source(body, about):
    """The hidden ending tells one source from another in a screen reader's list."""
    name = f'<span>Source and method<span class="sr"> for {about}</span></span>'
    return f'<details class="source"><summary>{name}</summary>{body}</details>'


def document(title, path):
    return record(
        title, digest(path), href=f"{CODE}/blob/{BRANCH}/{path.relative_to(ROOT).as_posix()}"
    )


def ladder():
    names = (
        "Simulation only",
        "Simulation with varied conditions",
        "Simulation validated against real data",
        "Validated on the supervised bench",
    )
    return (
        '<ol class="ladder">'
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


def basket(total, lit, label):
    """The floor of a coffee basket with one hole per case, filled from the middle outward."""
    holes = ""
    for i in range(total):
        away, angle = 7.4 * math.sqrt(i + 0.5), i * math.pi * (3 - math.sqrt(5))
        holes += (
            f'<circle class="{"on" if i < lit else "off"}" '
            f'cx="{away * math.cos(angle):.1f}" cy="{away * math.sin(angle):.1f}" r="4.4"/>'
        )
    rim = 7.4 * math.sqrt(total) + 5
    half = rim + 6
    return (
        f'<svg class="basket" viewBox="{-half:.1f} {-half:.1f} {2 * half:.1f} {2 * half:.1f}" '
        f'width="{2.4 * half:.0f}" role="img" aria-label="{label}">'
        f'<circle class="rim" r="{rim + 5:.1f}"/><circle class="rim" r="{rim:.1f}"/>{holes}</svg>'
    )


def marks(total, lit, of, caption, wrong=False):
    """Draw one hole per case, so a reader can count them. Cases that went wrong are red."""
    if not 0 <= lit <= total:
        raise ValueError("A figure cannot fill more holes than it has cases")
    floor = basket(total, lit, f"{total} {of}, {lit} {'went wrong' if wrong else 'filled'}")
    kind = ' class="wrong"' if wrong else ""
    return f"<figure{kind}>{floor}<figcaption>{caption}</figcaption></figure>"


def bar(part, whole, caption):
    return (
        f'<figure><svg class="bar" viewBox="0 0 {whole} 160" preserveAspectRatio="none" role="img" '
        f'aria-label="{part:,} of {whole:,}"><rect class="all" width="{whole}" height="160"/>'
        f'<rect class="on" width="{part}" height="160"/></svg>'
        f"<figcaption>{caption}</figcaption></figure>"
    )


def ruler(cards):
    """Average tracking error on one scale, drawn once for wide screens and once for phones."""
    starts, teacher, held, low, high = re.findall(r"\d+(?:\.\d+)?", cards["geometry"]["result"])
    worse = round(float(re.search(r"was ([\d.]+) mm", cards["act"]["interval"])[1]))
    labels = (
        (teacher, teacher, "start", "Knows the exact geometry", "Exact geometry", "thin"),
        (held, held, "end", "Stands still", "Stands still", "thin"),
        (low, high, "end", "One group of trained models", "One group of models", "thin hot-line"),
    )

    def draw(name, width, base, rows, text, size, tick, gap):
        def x(value):
            return f"{20 + float(value) * (width - 40) / 25:.1f}"

        ticks = "".join(f"M{x(i)} {base}v{tick * (2 if i % 5 == 0 else 1):g}" for i in range(0, 26))
        numbers = "".join(
            f'<text class="num" x="{x(i)}" y="{base + gap}" text-anchor="middle" '
            f'font-size="{text * 0.85:g}">{i}</text>'
            for i in range(0, 26, 5)
        )
        body = f'<path class="axis" stroke-width="{size / 5:g}" d="M{x(0)} {base}H{x(25)}{ticks}"/>'
        for (first, last, anchor, long, short, line), y in zip(labels, rows, strict=True):
            at = float(x((float(first) + float(last)) / 2))
            value = first if first == last else f"{first}–{last}"
            shift = -6 if anchor == "start" else 6
            tone = ' class="hot"' if first != last else ""
            body += (
                f'<path class="{line}" d="M{at:.1f} {y + 8}V{base - size}"/>'
                f'<text{tone} x="{at + shift:.1f}" y="{y}" text-anchor="{anchor}" '
                f'font-size="{text}">{long if name == "wide" else short} '
                f'<tspan font-weight="700">{value}</tspan></text>'
            )
        end = width - 20
        return (
            f'<svg class="{name}" viewBox="0 0 {width} {base + gap + 8}" aria-hidden="true">{body}'
            f"{numbers}"
            f'<path class="hot-line" stroke-width="{size * 1.6:g}" d="M{x(low)} {base}H{x(high)}"/>'
            f'<path class="way" d="M{end} {base - size}l{size * 1.3:g} {size}l{-size * 1.3:g} '
            f'{size}z"/>'
            f'<circle class="known" cx="{x(teacher)}" cy="{base}" r="{size}"/>'
            f'<circle class="held" cx="{x(held)}" cy="{base}" r="{size}" '
            f'stroke-width="{size / 4:g}"/></svg>'
        )

    wide = draw("wide", 1200, 150, (104, 68, 32), 25, 12, 18, 62)
    narrow = draw("narrow", 350, 150, (112, 72, 32), 16, 7, 8, 34)
    return (
        '<figure class="ruler"><div role="img" aria-label="Average distance from the target in '
        f"millimeters. A program that knows the exact geometry, {teacher}. An arm that stands "
        f'still, {held}. One group of trained models, {low} to {high}.">{wide}{narrow}</div>'
        "<figcaption>Average distance from a moving target, in millimeters, over "
        f"{starts} starts. Lower is better. Each arm starts on the target, so standing still shows "
        "how far the target itself moves. Off the right end: another trained model averaged "
        f"{worse} mm worse than standing still.</figcaption></figure>"
    )


def ball_counts():
    """Trials that showed the signs, as the falling-ball study and the one before it report them."""
    path = PROTOCOL / "continuous-sphere-catch.md"
    text = path.read_text()
    trials = int(re.search(r"Observation of the (\d+) target-plane trials", text)[1])
    rows = {
        name: (int(handover), int(all_four))
        for name, handover, all_four in re.findall(
            r"^\| (.+?) \| \d+ \| (\d+) \| \d+ \| (\d+) \|$", text, re.M
        )
    }
    ideal = rows["Object-centered optical diagnostic, native samples, keyed target reaction"]
    fixed = rows["Fixed camera, native samples, keyed target reaction"]
    # With normal friction the second hand held the ball. Without it the ball fell, every time.
    held, normal, mistaken, slippery = map(
        int,
        re.search(
            r"witnessed (\d+)/(\d+) disjoint native-friction cases and (\d+)/(\d+) disjoint "
            r"zero-setting cases",
            (PROTOCOL / "custody-seating-observations.md").read_text(),
        ).groups(),
    )
    population = json.loads(path.with_name("continuous-sphere-catch-study.json").read_text())
    if (
        "Receiving friction was set to zero." not in text
        or "both prior receiving friction settings in each" not in population["population"]
        or held != normal
        or normal + slippery != trials
        or not ideal[0] == fixed[0] == held + mistaken
    ):
        raise ValueError("Reconcile the friction settings with the falling-ball study")
    return {
        "BALL_TRIALS": trials,
        "BALL_HITS": ideal[1],
        "BALL_FIXED": fixed[1],
        "BALL_GRIPPY": normal,
        "BALL_MISTAKEN": f"{mistaken} of the {slippery}",
    }


def repair_counts():
    """Cases in the camera check, and how many of them the correction changed."""
    text = " ".join((PROTOCOL / "feed-fault-bench.md").read_text().split())
    total = int(re.search(r"for (\d+) cases and", text)[1])
    changed, same = re.search(
        r"The paired correction changes all (\d+) camera-stop and absent-frame cases\. .*? "
        r"Every metric in the other (\d+) paired cases is identical\.",
        text,
    ).groups()
    if int(changed) + int(same) != total:
        raise ValueError("Reconcile the camera correction with its protocol")
    return total, int(changed), int(same)


def owner_steps():
    steps = re.findall(r"^(\d+)\. \*\*(.+?)\.\*\*", LEDGER.read_text(), re.M)
    if [int(n) for n, _ in steps] != list(range(1, len(OBSERVATIONS) + 1)):
        raise ValueError("Owner procedure numbers or observation count changed")
    if not OPENINGS["roadmap"][0].startswith(f"{len(steps)} steps"):
        raise ValueError("The roadmap headline does not match the number of steps")
    return steps


def card_method(item, unit):
    key = item["id"]
    method = f"<h3>What was compared?</h3><p>{escape(item['question'])}</p>"
    method += f"<h3>How was it tested?</h3><p>{escape(item['method'])}</p>"
    method += f"<p>{unit}</p>"
    if key != "shutdown":
        method += f"<p>{escape(item['result'])}</p>"
    method += f"<p>{measurements(escape(item['interval']))} {escape(item['limit'])}</p>"
    if key == "shutdown":
        method += "<p>The retained after-repair log does not record the command.</p>"
    published = {
        "codec": ("Results in full", PROTOCOL / "codec-card-results.md"),
        "faults": ("Results in full", PROTOCOL / "feed-fault-bench.md"),
        "shutdown": ("How saving and shutdown work", PROTOCOL / "shutdown-confirmation.md"),
        "recorder": ("Dated working notes", STATE),
    }
    if key in published:
        method += document(*published[key])
    for ref in item["sources"]:
        if key in published and ref["sha256"] == digest(published[key][1]):
            continue  # The same file is linked just above, and it isn't private.
        kind = "original report"
        if key == "shutdown":
            kind = "original protocol" if "protocol" in ref["label"] else "original test log"
        if key == "recorder" and "Retained recorder" in ref["label"]:
            kind = "original inventory"
        method += record(ref["label"], ref["sha256"], kind)
    name = "exhibit_evidence.json"
    return method + record("Notebook evidence", digest(SITE / name), "extract", name)


def measurements(text):
    """Keep measured units and counted groups together, including at narrow widths."""
    return re.sub(
        r"\b[\d,]+(?:\.\d+)? (?:of [\d,]+|× \d+|mm|cm|m|ms|Hz|g)\b",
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


TOLD_IN_FULL = {"ball": "scene ", "act": "", "faults": "scene "}


def finding(key, kind, result, figures, limit, interval, method, more="", wide="", **counts):
    """The first three findings are told in full, by night and by day. Each other one is a row."""
    title = escape(FINDINGS[key].format(**counts))
    lead = f'<p class="result">{measurements(result)}</p>'
    notes = f'<p class="limit">{measurements(limit)}</p>' + (
        f'<p class="interval">{measurements(interval)}</p>'
        + (f'<p class="more">{more}</p>' if more else "")
    )
    details = source(method, title)
    head = f'<p class="kind">{kind.replace(" ·", "&nbsp;·")}</p><h2>{title}</h2>'
    if key in TOLD_IN_FULL:
        frame, body = (
            f"{TOLD_IN_FULL[key]}finding full-story",
            (
                f'{head}{wide}<div class="cols"><div>{lead}{notes}</div>'
                f'<div class="figs">{figures}</div>'
                f"</div>{details}"
            ),
        )
    else:
        frame, body = (
            "finding row",
            f'<div>{head}{lead}{notes}</div><div class="figs">{figures}</div>{details}',
        )
    return title, f'<article class="{frame}" id="{key}">{body}</article>'


def ball_finding():
    counts = ball_counts()
    total, ideal, fixed = (counts[k] for k in ("BALL_TRIALS", "BALL_HITS", "BALL_FIXED"))
    path = PROTOCOL / "continuous-sphere-catch.md"
    study = path.read_text()
    every = re.search(r"full factorial contains (\d+) continuous native trials", study)[1]
    method = (
        "<h3>What was compared?</h3><p>Four software signs of a finished handover, against what "
        "happened in the simulation: a solid sphere fell from two hands onto a flat plane.</p>"
        "<h3>What does each sign measure?</h3><p><b>Grasp:</b> force on both pads of the first "
        "hand, and less drop than free fall. <b>Handover:</b> the same at the second hand, after "
        "the first has gone. <b>Seating:</b> load on the plate at the right height, with the mark "
        "within ±15°. <b>Turn:</b> the mark seen on one side of the line, then on the other, while "
        "the plate carries the load.</p>"
        "<h3>How was it tested?</h3><p>The jaws don’t move in this simulation. A hand lets go by "
        "being taken away. Each trial was scored from a fixed camera looking straight down, and "
        f"again with ideal tracking of the ball. Both views read every sample. The {total} are the "
        f"trials with a landing plate and no added twist, out of {every} in the study.</p>"
    )
    slowed = PROTOCOL / "custody-seating-observations.md"
    fell, less = re.search(
        r"still fell \*\*([\d.]+) m in half a second\*\*.*?"
        r"least reduction in descent among the \d+ witnessed traces was ([\d.]+) m\.",
        slowed.read_text(),
        re.S,
    ).groups()
    light, heavy = re.search(
        r"The two counterexamples used the same disjoint held-out layout, .*? "
        r"at the two modeled masses of (\d+) and (\d+) g\.",
        study,
    ).groups()
    return finding(
        "ball",
        "Sim-only · One solid sphere and a flat plane",
        "In simulation, one hand let go of a ball, and it slipped through the second hand. In the "
        f"next half second it fell {float(fell):.2f} m, only {float(less) * 100:.0f} cm less than "
        "with no hand there at all. My handover sign took that for a hold.</p><p>The software "
        "looked for a grasp, a handover, seating in a dock and a turn. With ideal tracking and "
        f"every sample read, it found all four in {ideal} of {total} trials.",
        marks(
            total,
            ideal,
            "trials",
            f"<b>{ideal} of {total}</b> showed all four signs, with ideal tracking",
            wrong=True,
        )
        + marks(total, fixed, "trials", f"<b>{fixed} of {total}</b> did with a fixed camera"),
        "The picture is a drawing. In the simulation there was no dock and no handle, and the jaws "
        f"never moved. Both trials came from one layout, with a {light} g and a {heavy} g ball "
        "and no friction at the second hand. With ideal tracking or a fixed camera, the software "
        f"took a falling ball for a handover in {counts['BALL_MISTAKEN']} trials without friction. "
        f"In the {counts['BALL_GRIPPY']} with normal friction, the second hand did hold the ball "
        "until the simulation took the hand away. The software then took the landing for seating, "
        "but never saw all four signs. The counts don’t say how often this would happen on a real "
        "bench.",
        "Exact counts for these trials.",
        method
        + document("Falling-ball study", path)
        + document("How far a slowed ball fell", slowed),
        wide='<canvas class="band" data-draw="slip" role="img" aria-label="Drawing. A red ball '
        'slips out of the lower of two robot hands. The upper hand has already let go."></canvas>',
    )


def card_findings(cards):
    """The other eight findings. Most take their numbers from the pinned evidence extract."""
    act = cards["act"]
    count, policies, starts = re.findall(r"\d+", act["result"])
    if (count, policies) != ("12", "12"):
        raise ValueError("The policy headline does not match its card")
    error, level, lo, hi = (round(float(n)) for n in re.findall(r"\d+(?:\.\d+)?", act["interval"]))
    known = cards["geometry"]
    teacher = re.search(r"teacher averaged ([\d.]+) mm", known["result"])[1]
    yield finding(
        "act",
        "Sim-only · Image tracking · Learning on generated data",
        "When two hands hold one thing, they have to move together. So each model (roboticists "
        "say policy) had to follow a moving target, using simulated camera images. On each of "
        f"the same {starts} starts, {count} of {policies} tracked it less closely than the "
        "receiving arm did by holding still.</p><p>A program that was given the "
        f"exact geometry stayed {teacher} mm away on average, when the simulated arm made each "
        "movement in full. So the target could be followed.",
        marks(12, 12, "models", f"<b>{count} of {policies}</b> lost to holding still", wrong=True),
        "The same starts were reused across conditions. Contact, grip and handover were outside "
        "this test.",
        f"One of the twelve averaged {error} mm worse than holding still ({level}% interval {lo} "
        f"to {hi} mm).",
        card_method(act, "The stationary comparison uses frozen RGB ACT policies.")
        + f"<h3>And with the exact geometry?</h3><p>{escape(known['method'])} "
        f"{escape(known['result'])} {escape(known['interval'])} {escape(known['limit'])}</p>"
        + "".join(
            record(ref["label"], ref["sha256"], "original report") for ref in known["sources"]
        ),
        wide=ruler(cards),
    )

    faults = cards["faults"]
    caught, cases, seen, frozen = re.findall(r"\d+", faults["result"])
    absent_frame_timing(caught, cases)
    yield finding(
        "faults",
        "Software stand-ins · Fixed list of faults",
        "When a picture went missing, the repaired software ordered a stop and raised a fault at "
        f"once, in {caught} of {cases} cases. When the picture froze but its timestamps kept "
        f"moving, it ordered a stop in {seen} of {frozen}.</p><p>Two matching pictures don’t prove "
        "that a camera froze, because a still scene can look the same. A real sensor’s noise might "
        "tell them apart, and I haven’t tested that.",
        marks(
            int(cases), int(caught), "cases", f"<b>{caught} of {cases}</b> missing pictures caught"
        )
        + marks(
            int(frozen), int(seen), "cases", f"<b>{seen} of {frozen}</b> frozen pictures caught"
        ),
        "Stopping keeps the motors on, at the last target. There were no real cameras or arms in "
        "these tests, so they can’t say how far a real arm would move before it stopped.",
        "Exact counts for these cases.",
        card_method(faults, "Software fixture · Fixed fault matrix"),
        link("corrections.html#camera", "Read how the camera check was corrected")
        + ask(
            "Tell me how you would spot it",
            "How can software spot a frozen camera when its timestamps look normal?",
        ),
    )

    codec = cards["codec"]
    groups, group_total, shown = map(int, re.findall(r"\d+", codec["result"]))
    results = (PROTOCOL / "codec-card-results.md").read_text()
    table = re.findall(r"^\| (Clean|Restyled, valid) \| (\d+) \| (\d+) \|", results, re.M)
    accepted = {name: (int(before), int(after)) for name, before, after in table}
    before, after, checked = re.search(
        r"^\| Clean \| \d+ \| \d+ \| ([\d.]+) \| ([\d.]+) \| ([\d.]+) \|$", results, re.M
    ).groups()
    if accepted["Clean"] != (shown, 0) or f"hold controller scored {checked} mm" not in results:
        raise ValueError("Reconcile the image check with its results")
    early, tried = re.search(
        r"used eight other starts .*? and admitted (\d+)/(\d+) clean primary images", results
    ).groups()
    yield finding(
        "codec",
        "Sim-only · AV1 and one crop",
        "A card is a small picture that shows which way to move. A small trained model follows it, "
        "and a strict check must accept the picture first. The check expected pictures saved "
        "without loss. Once they had been through AV1 video, it refused every clean card, in "
        f"{groups} of {group_total} start groups.</p><p>The model could still follow them. It "
        f"stayed {after} mm from its target on average, against {before} mm before the video. "
        f"Stopped by the check, it averaged {checked} mm away, the same as standing still.",
        marks(shown, shown, "cards", f"<b>{shown} of {shown}</b> clean cards accepted before AV1")
        + marks(shown, 0, "cards", f"<b>0 of {shown}</b> accepted after"),
        f"Of {shown} valid cards drawn in another style, {accepted['Restyled, valid'][1]} still "
        f"got through. In an earlier run on eight other starts, {early} of {tried} clean cards did "
        "too. Other codecs, crops, cameras and checks need their own test.",
        codec["interval"],
        card_method(codec, "Sim-only · Learning on generated data"),
        link("inspect.html#replay", "Replay one of these decisions"),
    )
    yield reach_finding()
    yield placement_finding()

    recorder = cards["recorder"]
    first, second, qualified = [
        tuple(map(int, pair)) for pair in re.findall(r"(\d+)/(\d+)", recorder["result"])[:3]
    ]
    yield finding(
        "recorder",
        "Software stand-ins · Shared Mac",
        "The recorder would save demonstrations, with a fixed number of moments to save in each "
        "run. On a shared Mac, with a fallback setting forced on, the original one (the reports "
        f"say stock) started {first[0]:,} of {first[1]:,} in one run and {second[0]:,} of "
        f"{second[1]:,} in another. A candidate passed both checks in {qualified[0]} of "
        f"{qualified[1]} scored runs.",
        bar(*first, f"<b>{first[0]:,} of {first[1]:,}</b> moments started, in one run")
        + bar(*second, f"<b>{second[0]:,} of {second[1]:,}</b> moments started, in another run")
        + marks(
            *qualified[::-1],
            "runs",
            f"<b>{qualified[0]} of {qualified[1]}</b> scored runs passed, for the candidate",
        ),
        "Two comparison runs I had planned were missing, so the original recorder stayed.",
        "These counts are for this one Mac, not for recorders in general.",
        card_method(recorder, "Software stand-ins · Shared Mac"),
        link("corrections.html#recorder", "Read how the recorder decision was corrected"),
    )

    shutdown = cards["shutdown"]
    failed, interrupted, checks = re.findall(
        r"(\d+) of (\d+) .*? All (\d+) checks", shutdown["result"]
    )[0]
    yield finding(
        "shutdown",
        "Software test · Recordings on one computer",
        f"Before the repair, {failed} of {interrupted} interrupted-save cases failed. After it, "
        "cleanup keeps the rows that were already in the index, and all "
        f"{checks} checks in the after-repair run passed.",
        marks(
            int(interrupted),
            int(failed),
            "saves",
            f"<b>{failed} of {interrupted}</b> interrupted saves failed before",
            wrong=True,
        )
        + marks(
            int(checks),
            int(checks),
            "checks",
            f"<b>{checks} of {checks}</b> dataset checks passed after",
        ),
        "This doesn’t show that a real arm’s power was cut.",
        "Software checks only, on one computer.",
        card_method(shutdown, "Interrupted-save cases before repair and checks after repair."),
        link("corrections.html#shutdown", "Read how saving was repaired"),
    )
    yield host_finding()


def placement_finding():
    path = PROTOCOL / "task1-placement-study.md"
    text = path.read_text()
    dock = text.split("## Results\n\n", 1)[1].split(" The table", 1)[0]
    terminal = re.search(r"All \d+ cooperative handover terminals.*?\.", text)[0]
    count, positions, mass = re.search(
        r"(\w+) of (\d+) discrete dock centers .*? (\d+) g load", dock
    ).groups()
    needed = (
        "All five lie in the lowest plane.",
        "three branches",
        "including intersecting controls",
    )
    if any(words not in text for words in needed):
        raise ValueError("Reconcile the dock positions with the placement study")
    stand_in = re.search(r"limiting classes of (\d+)\s+gripper-to-gripper", STATE.read_text())[1]
    passed = {"Five": 5, "Four": 4}[count]
    n = re.search(r"All (\d+)", terminal)[1]
    load = f"{mass} g load"
    quoted = escape(dock).replace(load, f'<span class="quantity">{load}</span>')
    method = (
        f"<h3>What was compared?</h3><p>{quoted} {escape(terminal)}</p>"
        "<h3>How was it tested?</h3><p>The finite solver used a vertical tool and turn proxy.</p>"
    )
    return finding(
        "placement",
        "Sim-only · Deterministic model",
        f"In simulation, {passed} of {positions} dock positions passed, all at the lowest height. "
        "The arm could make the turn there within its limits, and on paper its motors were strong "
        f"enough for a {mass} g load held still.</p><p>All {n} handover poses taken from an "
        "earlier study brought the arms closer to each other or to the table than the software’s "
        "own limits allow. In those poses both hands close on one virtual ball, not on the basket. "
        "Half were controls, picked because the two hands overlap.",
        marks(int(positions), passed, "dock positions", f"<b>{passed} of {positions}</b> passed"),
        f"Three tries at each of the other {int(positions) - passed} positions found no passing "
        f"pose, which doesn’t rule them out. For {stand_in} of the {n} handover poses, the "
        "tightest limit stands in for a gap nobody has measured yet. No grip, route, seating or "
        "real motor strength was tested.",
        "Exact counts for these positions and poses.",
        method + document("Placement study", path),
        count=count,
        positions=positions,
    )


def host_finding():
    timing = STATE.read_text().split("## December 1 · native timing and startup cleanup", 1)[1]
    images, chunks, budget = re.search(
        r"three generated (\d+ × \d+) images.\s+All (\d+) requested chunks "
        r"returned within the ([\d.]+) ms",
        timing,
    ).groups()
    method = (
        "<h3>What was compared?</h3><p>Requested chunks and the turnaround budget.</p>"
        "<h3>How was it tested?</h3><p>The untrained ACT fixture ran on the host. "
        "These are exact counts for this workload.</p>"
    )
    return finding(
        "host",
        "Measured on one computer",
        "A model answers with a short run of movements at a time, called an action chunk. On the "
        f"M4 Pro on 1 December, all {chunks} requested action chunks came back within the "
        f"{budget} ms budget. The model was an untrained stand-in, and its three {images} images "
        "were generated.",
        marks(int(chunks), int(chunks), "chunks", f"<b>{chunks} of {chunks}</b> in time"),
        "Camera, serial and physical timing remain unmeasured.",
        "The operating system has been updated since, and I haven’t repeated the measurement on "
        "the new version.",
        method + document("Dated working notes, 1 December", STATE),
    )


def reach_finding():
    """The headline, counts and limits follow the public study summary."""
    reach = PROTOCOL / "arm-reach-study.md"
    text = reach.read_text()
    result = text.split("## Results\n\n", 1)[1].split("\n", 1)[0]
    limit = text.split("## Limits\n\n", 1)[1].split("\n", 1)[0]
    digests = dict(re.findall(r"(Study inventory|Study report) SHA-256: `([a-f0-9]{64})`", text))
    gaps, own = re.search(
        r"The three replays left (\d+) separation intervals unresolved, .*?: (\d+) limited by the "
        r"camera mount and moving jaw of one hand",
        text,
    ).groups()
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
        or "The 8 excluded cases are the 10 mm grip depths." not in text
        or "The study had no known-good six-step route that the second program" not in text
    ):
        raise ValueError("Reconcile the arm reach finding with its study summary")
    method = (
        "<h3>What was compared?</h3><p>Sixteen enrolled cases: eight grip arrangements, each "
        "with either arm as donor. For each eligible case, shared poses and joint-space "
        "routes for a six-step handover.</p>"
        "<h3>How was it tested?</h3><p>One program searched. A second program replayed "
        "complete candidates and had to bound the clearance between successive recorded "
        f"positions.</p><p>{escape(result)}</p><p>{escape(limit)}</p>"
    )
    name = "sources/arm-reach-study.md.txt"
    records = record("Arm reach study · public summary", digest(reach), "public summary", name)
    records += record("Study inventory · private records", digests["Study inventory"], "inventory")
    records += record("Study report · private", digests["Study report"], "original report")
    return finding(
        "reach",
        "Sim-only · Kinematics and geometry",
        f"In the model the two arms stand side by side, {spacing()} apart. In 8 of 16 cases both "
        "hands could reach the basket at once, by geometry alone and only with the tips of the "
        "jaws. The other eight held it 10 mm deeper in the jaws and failed a grip check first, so "
        "reach was never tried there.</p><p>Of 80 tries at a full six-move route, four were "
        "complete. A second program replayed three of them and confirmed none.",
        marks(16, 8, "cases", "<b>8 of 16</b> cases passed the grip check, by geometry")
        + marks(80, 4, "route attempts", "<b>4 of 80</b> route attempts were complete")
        + marks(3, 0, "replayed routes", "<b>0 of 3</b> replayed routes were confirmed"),
        "A route may still exist. The replays showed no unwanted contact at the recorded "
        f"positions. Between them, {gaps} gaps are unresolved, {own} of them between one hand’s "
        "own camera mount and its moving jaw. Grip, force and load weren’t tested. The checking "
        "program was not first tried on a route known to be good.",
        "Exact counts over a fixed list of cases.",
        method + records,
        ask(
            "Tell me how you would prove it",
            "How do you prove an arm hit nothing between two recorded positions?",
        ),
    )


def ask(label, question):
    """A link that starts the reader's message with this question."""
    return f'<a href="#talk" data-about="{question}">{label}</a>'


def findings(cards):
    entries = [ball_finding(), *card_findings(cards)]
    keys = [re.search(r'id="(\w+)"', body)[1] for _, body in entries]
    if keys != list(FINDINGS) or len(keys) != 9:  # The page says there are nine.
        raise ValueError("The findings and their headlines are out of step")
    jump = "".join(
        f'<li><a href="#{key}">{title}</a></li>'
        for key, (title, _) in zip(keys, entries, strict=True)
    )
    return "".join(body for _, body in entries), (
        f'<ol class="jump">{jump}</ol><p class="limit key-line">In the figures, each hole is one '
        "case. The filled ones are counted, and red ones went wrong. The rest stay empty. More "
        "tests are in the code.</p>"
    )


def day(iso):
    year, month, number = iso.split("-")
    return f"{int(number)} {MONTHS[int(month) - 1]} {year}"


MONTHS = (
    "January February March April May June July August September October November December"
).split()


REPAIR = (
    (
        "Write the rules",
        "What will be tested, and what counts, before the test code exists.",
        "3b35b65501458b2bb1cd066fe206dad567876f77",
        "See the rules",
    ),
    (
        "Run it",
        "{total} cases. They expose a check that is one step late.",
        "abf5aaa60106a89910edc10b3afe8164e7f87937",
        "See the code that ran it",
    ),
    (
        "Write new rules",
        "What the repair must change, and what it must leave alone.",
        "390bef3f271e52f93d27f6f7b7b0971b26a1f151",
        "See the new rules",
    ),
    (
        "Fix it and run all {total} again",
        "The old result stays on record beside the new one.",
        "e6a736c10e5b8ee84c0c606b85ca74b7a1db9eb4",
        "See the fix",
    ),
)


def repair():
    """One mistake in four steps, each with its public commit, and what the correction changed."""
    total, changed, same = repair_counts()
    steps = "".join(
        f"<li><h3>{name.format(total=total)}</h3><p>{about.format(total=total)}</p>"
        f"{link(f'{CODE}/commit/{commit}', label)}</li>"
        for name, about, commit, label in REPAIR
    )
    return (
        '<p class="deck">The camera check reacted one step late. Here are the rules, the code and '
        "the fix, in public and in order. It all ran on software stand-ins, and the raw records "
        f'are private.</p><ol class="repair after">{steps}</ol><figure class="fix">'
        f"{basket(total, changed, f'{total} cases, {changed} changed')}<figcaption>"
        f"<span><b>{changed}</b> cases now react one step earlier</span>"
        f"<span><b>{same}</b> measured the same as before</span></figcaption></figure>"
    )


def changes(receipts):
    dates = {
        title: f"2026-{month}-{int(number):02d}"
        for name, number, title in re.findall(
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
        "recorder": ("findings.html#recorder", "Read the recorder finding"),
        "shutdown": ("findings.html#shutdown", "Read the saving finding"),
        "pacing": ("findings.html#recorder", "Read the recorder finding"),
        "camera": ("inspect.html#queue", "Compare stopped-camera timing on software stand-ins"),
    }
    entries, jump = [], []
    newest_first = sorted(dated, key=lambda k: (-int(dated[k].replace("-", "")), k))
    for key in sorted(newest_first, key="camera".__ne__):  # The camera story leads the page.
        title, kind, before, change, limit = PLAIN_CORRECTIONS[key]
        lab_title, _, was, now, still = CORRECTIONS[key]
        details = document(*documents[key])
        if key != "recorder":
            details += document("Dated working notes", STATE)
        details = (
            f"<h3>The same correction, in the lab’s terms</h3><p>{lab_title}. {was} "
            f"{now} {still}</p>{details}"
        )
        decided = ""
        if key == "recorder":
            date = receipts["recorder_decision_date"]
            decided = f'&nbsp;· Original decision <time datetime="{date}">{day(date)}</time>'
        jump.append(
            f'<li><a href="#{key}">{title}<time datetime="{dated[key]}">{day(dated[key])}</time>'
            "</a></li>"
        )
        onward = f'<p class="more">{link(*targets[key])}</p>' if key in targets else ""
        kind = kind.replace("stand-ins", '<span class="whole">stand-ins</span>')
        entries.append(f"""<article class="note" id="{key}">
<p class="kind"><time datetime="{dated[key]}">{day(dated[key])}</time>&nbsp;·
{kind.replace(" ·", "&nbsp;·")}{decided}</p>
<h2>{title}</h2>
{repair() if key == "camera" else ""}<div class="swap after"><div class="before"><h3>Before</h3>
<p>{before}</p></div><div class="now"><h3>Now</h3><p>{change}</p></div></div>
<div class="cols after"><p class="limit"><b>Still open.</b> {limit}</p>
{onward}</div>{source(details, title)}</article>""")
    notes = "".join(
        f'<li><time datetime="{date}">{day(date)}</time><p>{summary}</p></li>'
        for date, summary in zip(log_dates, NOTES.values(), strict=True)
    )
    return (
        "".join(entries) + '<section class="block" id="lab-log"><details class="group"><summary>'
        "<h2>Lab log</h2><span>Short notes from the working record, in the lab’s own terms</span>"
        '</summary><p class="limit">Only linked evidence supports a finding.</p>'
        f'<ol class="log">{notes}</ol>'
        f"{source(document('Dated working notes', STATE), 'the lab log')}</details></section>"
    ), f'<ol class="jump">{"".join(jump)}</ol>'


def bench():
    stages = (
        "Grasp the basket",
        "Pass it across",
        "Seat it within ±15° of the mark",
        "Turn it past the mark",
    )
    design, rubric = DESIGN.read_text(), PROTOCOL / "task1-milestones.md"
    if "seating within ±15° of the mark" not in rubric.read_text() or "≤ 120 g" not in design:
        raise ValueError("Reconcile the bench page with the task rubric and the design")
    return fill(
        "bench",
        {
            "KEY": "".join(
                f"<li><b>{i}</b><h3>{name}</h3><p>{detail}</p></li>"
                for i, (name, detail) in enumerate(KEY, 1)
            ),
            "LABELS": "".join(
                f"<li><b>{i}</b><span>{name}</span></li>" for i, (name, _) in enumerate(KEY, 1)
            ),
            "GOALS": "".join(f"<li><i></i><h3>{name}</h3></li>" for name in stages),
            "TASK_SOURCE": source(document("Task rubric", rubric), "the task"),
            "MODEL": re.search(r"two (SO-ARM\d+) leader-follower pairs", README.read_text())[1],
            "SERVOS": re.search(r"six (STS\d+) per arm", design)[1],
            "REACH": re.search(r"Reach \| (\d+ mm) shoulder-lift axis", design)[1],
            "CLOCK": clock(),
            "SPACING": spacing(),
            "RIG_SOURCE": source(
                document("Project description", README) + document("Planned bench design", DESIGN),
                "the planned rig",
            ),
            **words("rig"),
        },
    )


def clock():
    return re.search(r"(\d+ Hz) actuation clock", DESIGN.read_text())[1]


def spacing():
    """How far apart the simulations stand the two arms."""
    text = (PROTOCOL / "arm-reach-study.md").read_text()
    return re.search(r"zero yaw, an assumed (\d+ mm) spacing", text)[1]


def reached():
    text = (PROTOCOL / "arm-reach-study.md").read_text()
    return re.search(r"^(8 of 16) cases passed the grip check", text, re.M)[1]


def control():
    return fill(
        "how",
        {
            "REACHED": reached(),
            "CLOCK": clock().split()[0],
            "CONTROL_SOURCE": source(document("Control architecture", DESIGN), "the supervisor"),
            "PRINCIPLES": definitions(PRINCIPLES),
            "STOPS": "".join(
                f'<li><canvas data-draw="{picture}" aria-hidden="true"></canvas><h3>{name}</h3>'
                f"<p>{about}</p><code>{code}</code></li>"
                for picture, name, code, about in STOPS
            ),
            "STOP_SOURCE": source(
                document("Shutdown confirmation", PROTOCOL / "shutdown-confirmation.md")
                + document("Evaluation protocol", PROTOCOL / "evaluation.md"),
                "the three ways to stop",
            ),
            "MODES": definitions(MODES),
            **words("how"),
        },
    )


def home_page(cards):
    total, changed, same = repair_counts()
    caught, cases, seen, frozen = re.findall(r"\d+", cards["faults"]["result"])
    count, policies, starts = re.findall(r"\d+", cards["act"]["result"])
    steps = len(owner_steps())
    balls = {k: v for k, v in ball_counts().items() if k != "BALL_FIXED"}
    return fill(
        "home",
        {
            **balls,
            "BALL": fill("ball", {}),
            "MISSING": f"{caught} of {cases}",
            "FROZEN": f"{seen} of {frozen}",
            "RULER": ruler(cards),
            "POLICIES": f"{count} of {policies}",
            "STARTS": starts,
            "CASES": total,
            "CHANGED": changed,
            "SAME": same,
            "CELLS": basket(total, changed, f"{total} cases, {changed} changed"),
            "STEPS": steps,
            "LAMPS": f'<div class="lamps" role="img" aria-label="{steps} steps, none done">'
            + "<i></i>" * steps
            + "</div>",
        },
    )


def investors(cards):
    """The same results and limits as the findings, in the order an investor asks for them."""
    balls = ball_counts()
    trials, fixed = balls["BALL_TRIALS"], balls.pop("BALL_FIXED")
    count, models, starts = map(int, re.findall(r"\d+", cards["act"]["result"]))
    shown = int(re.findall(r"\d+", cards["codec"]["result"])[2])
    caught, cases, seen, frozen = map(int, re.findall(r"\d+", cards["faults"]["result"]))
    others = "".join(
        f'<article class="row"><div><h3>{escape(FINDINGS[key])}</h3><p>{about}</p>'
        f'<p class="limit">{limit}</p><p class="more">{link(f"findings.html#{key}", label)}</p>'
        f'</div><div class="figs">{figures}</div></article>'
        for key, about, limit, label, figures in (
            (
                "act",
                "Two hands that hold one thing have to move together. Twelve trained models used "
                "simulated camera images to follow a moving target. All twelve tracked it less "
                "closely than an arm that never moved. A program that was given the exact geometry "
                "stayed about 4&nbsp;mm away, so the target could be followed.",
                f"Simulation, with generated training data and the same {starts} starts for each "
                "model. No grasp was tested.",
                "Read about the twelve",
                marks(models, count, "models", f"<b>{count} of {models}</b> lost", wrong=True),
            ),
            (
                "codec",
                "A card shows which way to move, and a strict check must accept the picture first. "
                "It accepted every clean card from the original pictures. Once they had been "
                "through AV1 video, it accepted none, though the model could still follow them.",
                "Simulation. One codec and one crop. Others need their own test.",
                "Read the video test",
                marks(shown, shown, "cards", f"<b>{shown} of {shown}</b> accepted before")
                + marks(shown, 0, "cards", f"<b>0 of {shown}</b> accepted after"),
            ),
            (
                "faults",
                "When a picture went missing, the repaired software ordered a stop at once. When "
                "the picture froze but its timestamps kept moving, it never ordered a stop.",
                "Software stand-ins for the model, the arms and the cameras. This doesn’t show how "
                "far a real arm would move.",
                "Read the camera test",
                marks(cases, caught, "cases", f"<b>{caught} of {cases}</b> missing pictures caught")
                + marks(frozen, seen, "cases", f"<b>{seen} of {frozen}</b> frozen pictures caught"),
            ),
        )
    )
    return fill(
        "investors",
        {
            **balls,
            "BALL": fill("ball", {}),
            "BALL_FIGURES": marks(
                trials,
                balls["BALL_HITS"],
                "trials",
                f"<b>{balls['BALL_HITS']} of {trials}</b> showed all four signs, with ideal "
                "tracking",
                wrong=True,
            )
            + marks(
                trials,
                fixed,
                "trials",
                f"<b>{fixed} of {trials}</b> did with a fixed camera",
            ),
            "OTHERS": others,
            "REPAIR": repair(),
            "REACHED": reached(),
            "STEPS": len(owner_steps()),
        },
    )


GROUPS = (
    ("Backup and restore", "A second copy, kept somewhere else, and proof that it restores.", 1, 1),
    ("Environment", "The software and the computer, checked and recorded.", 2, 3),
    ("Cameras and electronics", "USB power only. No arm has power yet.", 4, 10),
    ("First power and week 0", "The first time a motor is switched on.", 11, 14),
    ("Calibration and limits", "What the arms weigh, lift and hold, measured.", 15, 25),
    (
        "Causing faults on purpose",
        "Cutting power, signals and software, under supervision.",
        26,
        29,
    ),
    ("Pilot and dataset", "People doing the task, with every recording reviewed.", 30, 37),
    ("Training and evaluation", "Training a model, then scoring it blind.", 38, 44),
)


def roadmap():
    steps = owner_steps()
    if [n for _, _, a, b in GROUPS for n in range(a, b + 1)] != [int(n) for n, _ in steps]:
        raise ValueError("The roadmap groups do not cover every step once")
    rows = []
    for (i, label), plain, observation in zip(steps, STEPS, OBSERVATIONS, strict=True):
        rows.append(
            f'<li class="owner-step" id="step-{i}"><span class="num">{i}</span>'
            f"<div><h3>{plain}</h3>"
            f"<small>In the lab’s list: {escape(label.split(' — ')[0])}</small>"
            f"<small>{'Next' if i == '1' else 'Pending'} · No result recorded</small></div>"
            f"<p>{escape(observation)}</p></li>"
        )

    def about(a, b):
        return f"Step {a}" if a == b else f"Steps {a} to {b}"

    groups = "".join(
        f'<details class="group" id="{name.lower().replace(" ", "-")}"{" open" if a == 1 else ""}>'
        f"<summary><h2>{name}</h2><span>{about(a, b)}. {text}</span></summary>"
        f"<ol>{''.join(rows[a - 1 : b])}</ol></details>"
        for name, text, a, b in GROUPS
    )
    marked = {1: ' class="open-step"', 11: ' class="first-power"'}
    lights = "".join(
        f'<li><p>{name}</p><ol start="{a}">'
        + "".join(
            f'<li><a href="#step-{i}"{marked.get(i, "")} aria-label="Step {i}: {STEPS[i - 1]}">'
            f"{i}</a></li>"
            for i in range(a, b + 1)
        )
        + "</ol></li>"
        for name, _, a, b in GROUPS
    )
    return (
        '<section class="block"><p class="after-list">These are the steps on the bench. Each lists '
        "the observation it needs. In simulation, the next study asks about weight: does the grip "
        "hold while the load passes? It hasn’t been approved or run. "
        '<a href="findings.html">The studies so far are in Findings</a>.</p>'
        f"{groups}"
        f"{source(document('Owner procedure, step by step', LEDGER), 'the steps')}</section>"
    ), f'<ol class="lit">{lights}</ol>'


def evidence():
    fields = dict(re.findall(r"^\| ([a-z_]+) \| (.+?) \|$", README.read_text(), re.M))
    if fields.keys() != TRUST.keys():
        raise ValueError("Trust vocabulary changed")
    rows = ""
    for key, (question, meaning) in TRUST.items():
        allowed = re.sub(
            r"\w+", r'<span class="whole">\g<0></span>', escape(fields[key].split(" (")[0])
        )
        rows += (
            f'<tr><th scope="row">{question}</th><td data-label="Field"><code>{key}</code></td>'
            f'<td data-label="Allowed values"><code>{allowed}</code></td>'
            f'<td data-label="What it means">{meaning}</td></tr>'
        )
    marks_file = ROOT / "configs/gates/promotion.yaml"
    limits = marks_file.read_text()
    ticks = int(re.search(r"min_ticks: (\d+)", limits)[1])
    p99 = float(re.search(r"p99_max_ms: ([\d.]+)", limits)[1])
    if "max_violating_frames: 0 " not in limits:
        raise ValueError("Reconcile the pass marks with their file")
    boundary = re.search(r"boundary sentence verbatim:\n\n> (.+)", BOUNDARY.read_text())[1]
    return fill(
        "evidence",
        {
            "LADDER": ladder(),
            "DECISIONS": definitions(DECISIONS),
            "TICKS": f"{ticks:,}",
            "SLOWEST": f"{p99:g}",
            "PROMOTION_SOURCE": source(document("Pass marks", marks_file), "the pass marks"),
            "FIELDS": rows,
            "FIELD_SOURCE": source(
                f"<p>{escape(boundary)}</p>"
                + document("Trust boundary", BOUNDARY)
                + document("Trust states", README),
                "the fields",
            ),
            "CREDIT_SOURCE": source(document("Project lineage", DESIGN), "the credits"),
            **words("trust"),
        },
    )


ASSETS = (
    "editorial.css",
    "inspect.css",
    "plain.css",
    "parts.js",
    "stage.js",
    "site.js",
    "favicon.svg",
    "card.jpg",
    "card-investors.jpg",
    "replay.js",
    "exhibit_evidence.json",
)


def build(destination, generate, study, queue):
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
    for name in ASSETS:
        shutil.copyfile(SITE / name, destination / name)
    for name in ("fonts", "stills"):
        shutil.copytree(SITE / name, destination / name, dirs_exist_ok=True)
    shutil.copyfile(study, destination / "study.json")
    shutil.copyfile(queue, destination / "queue.json")
    pages = {
        "index": (home_page(cards),),
        "rig": (bench(),),
        "how": (control(),),
        "findings": findings(cards),
        "corrections": changes(receipts),
        "roadmap": roadmap(),
        "trust": (evidence(),),
        "investors": (investors(cards),),
        "404": ("",),
    }
    for route, content in pages.items():
        (destination / f"{route}.html").write_text(page(route, *content))
    # GitHub shows this page at any wrong address, so its links start from the site's root.
    lost = destination / "404.html"
    lost.write_text(re.sub(r'(href|src)="(?!\w+:|#)', r'\1="/Kedalion/', lost.read_text()))
    files = sorted(p for p in destination.rglob("*") if p.is_file() and p.name != "SHA256SUMS")
    (destination / "SHA256SUMS").write_text(
        "".join(f"{digest(p)}  {p.relative_to(destination)}\n" for p in files)
    )
