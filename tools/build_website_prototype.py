"""Build the read-only file-URL exhibit from a reviewed synthetic extract and figure receipt."""

import argparse
import base64
import hashlib
import json
import math
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "docs/design/prototype"
FIGURES = SITE.parent / "figures"
STUDY_DIGEST = "8dd0f71273e2d7d63216e71895aee4c4e229298bcf083a0a2369a7042e1b1170"
NAMES = {
    "clean": "Clean",
    "style": "Restyled, valid",
    "swap": "Opposite valid",
    "blank": "Blank observation",
    "scramble": "Scrambled ink",
    "notch": "One-pixel notch",
    "off_axis": "Offset second bar",
    "multitone": "Third gray level",
    "missing": "Missing observation",
}
STAGES = ("Grasp", "Accepted handover", "Seat within ±15°", "Rotate past the mark")
SCOPE = (
    "Single-lab evidence from one supervised SO-ARM101 bench or its simulation, labeled by scope; "
    "it is not independently authenticated and grants no deployment permission."
)
RULE = (
    "A 64 × 48 uint8 card passes only with a uniform border, exactly two levels, and an interior "
    "elongated axis-aligned glyph of one filled even-length bar (follow) or two equal aligned "
    "bars separated by a positive even gap (mirror), in either orientation or polarity."
)


def checked(path, digest):
    value = path.read_bytes()
    if hashlib.sha256(value).hexdigest() != digest:
        raise ValueError(f"Source digest differs: {path.name}")
    return value


def table(headers, rows, caption="", *, stacked=False):
    title = f"<caption>{escape(caption)}</caption>" if caption else ""
    head = "".join(f"<th scope='col'>{escape(str(cell))}</th>" for cell in headers)
    labels = [f' data-label="{escape(h)}"' if stacked else "" for h in headers[1:]]
    body = []
    for first, *cells in rows:
        content = "".join(
            f"<td{label}>{escape(str(cell))}</td>"
            for label, cell in zip(labels, cells, strict=True)
        )
        body.append(f"<tr><th scope='row'>{escape(str(first))}</th>{content}</tr>")
    return f"<table>{title}<thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def picture():
    receipt = json.loads((FIGURES / "codec-card-example.json").read_bytes())
    sources = []
    pins = []
    for key, file in [
        ("mobile_png_sha256", "codec-card-example-mobile.png"),
        ("png_sha256", "codec-card-example.png"),
    ]:
        digest = receipt[key]
        src = "data:image/png;base64," + base64.b64encode(checked(FIGURES / file, digest)).decode()
        pins.append(digest)
        sources.append(src)
    return (
        f'<picture id="codec-plate"><source media="(max-width:639px)" data-sha="{pins[0]}" '
        f'srcset="{sources[0]}"><img data-sha="{pins[1]}" src="{sources[1]}" '
        'alt="Start 27924. The clean follow card passes before encoding and fails after. '
        "The single-pixel notch fails on both. Two magnified cutouts locate the notch. "
        'The shared absolute difference scale runs from zero to three gray levels."></picture>'
    )


def coverage(data):
    costs = data["clean_costs_mm"]
    formatted = "".join(
        f"<div><b>{costs[k]:.2f} mm</b><span>{label}</span></div>"
        for k, label in [
            ("decoded_guarded", "Decoded + gate"),
            ("source_guarded", "Original + gate"),
            ("decoded_raw", "Decoded, no gate"),
        ]
    )
    return (SITE / "coverage.html.in").read_text().replace("@COSTS@", formatted).strip()


def card_svg(pixels):
    values = [v for v, n in pixels["runs"] for _ in range(n)]
    bg = values[0]
    rects = "".join(
        f'<rect x="{i % 64}" y="{i // 64}" width="1" height="1" fill="rgb({v},{v},{v})"/>'
        for i, v in enumerate(values)
        if v != bg
    )
    return (
        f'<svg role="img" aria-label="64 by 48 observed grayscale pixels" viewBox="0 0 64 48" '
        f'shape-rendering="crispEdges"><rect width="64" height="48" '
        f'fill="rgb({bg},{bg},{bg})"/>{rects}</svg>'
    )


def card_labels(condition):
    human, gate = condition["human_reading"], condition["gate_reading"]
    forwarded = "Yes" if condition["forwarded"] else "No"
    return (
        f"<div><b>Human reading:</b> {escape(human)}</div><div><b>Gate reading:</b> "
        f"{escape(gate)}</div><div><b>Forwarded:</b> {forwarded}</div>"
    )


def fmt(values):
    return ", ".join(f"{v:+.2f}" if abs(v) >= 0.005 else "0.00" for v in values)


def tick_rows(condition, tick):
    def values(policy):
        row = condition["policies"][policy][tick]
        first = row["first_mae_deg"]
        absent = (
            "— · Observation absent · no model proposal"
            if condition["pixels"] is None
            else "— · Opening hold"
        )
        return [
            "64 × 48" if condition["pixels"] is not None else "— · Observation absent",
            fmt(row["proposed"]) if row["proposed"] is not None else absent,
            fmt(row["issued"]),
            fmt(row["executed"]),
            "Yes" if any(row["clipped"]) else "No",
            "— · Slot 1 only" if first is None else f"{first:.2f}",
            f"{math.hypot(*row['receiver']):.2f}",
            f"{math.hypot(*row['gap']):.2f}",
        ]

    labels = [
        ("Pixel input extent", "pixels"),
        ("Proposed", "°"),
        ("Issued", "°"),
        ("Simulated executed after limits", "°"),
        ("Clipped", "flag"),
        ("Slot 1 joint MAE", "°"),
        ("Displacement (XYZ)", "mm"),
        ("Tracking error (XYZ)", "mm"),
    ]
    if tick is None:
        return "".join(
            f"<tr><th scope='row'>{label}</th><td>{unit}</td>"
            '<td data-label="Ungated"></td><td data-label="Gated"></td></tr>'
            for label, unit in labels
        )
    return "".join(
        f"<tr><th scope='row'>{label}</th><td>{unit}</td><td>{a}</td><td>{b}</td></tr>"
        for (label, unit), a, b in zip(labels, values("raw"), values("guarded"), strict=True)
    )


TRACKS = ("Donor", "Ungated", "Gated", "Ungated gap", "Gated gap")


def coords(condition):
    axes = "XY" if condition else "XYZ"  # Inspect fills its own table, with height.
    headers = ["Slot", *(f"{name} {axes}" for name in TRACKS)]
    caption = f"Site offsets and target gaps · {axes} in millimeters"
    if condition is None:
        return table(headers, [], caption)
    rows = []
    for tick, (raw, guard) in enumerate(
        zip(*[condition["policies"][k] for k in ("raw", "guarded")], strict=True)
    ):
        rows.append(
            [
                tick,
                fmt(raw["donor"][:2]),
                fmt(raw["receiver"][:2]),
                fmt(guard["receiver"][:2]),
                fmt(raw["gap"][:2]),
                fmt(guard["gap"][:2]),
            ]
        )
    return table(headers, rows, caption)


def plots(condition, tick):
    policies = condition["policies"]
    extent = max(
        1,
        *(
            abs(v)
            for rows in policies.values()
            for row in rows
            for k in ("donor", "receiver")
            for v in row[k][:2]
        ),
    )
    extent = math.ceil(extent / 10) * 10

    def xy(vector):
        return f"{176 + 104 * vector[0] / extent:.2f},{123 - 104 * vector[1] / extent:.2f}"

    def one(keys, title, extra=""):
        drawing = '<path d="M72 123H280M176 19V227" fill="none" stroke="#a6b3ad"/>'
        drawing += '<g fill="#46595f" font-size="11">'
        drawing += '<text x="264" y="139">X mm</text><text x="179" y="18">Y mm</text>'
        drawing += (
            f'<text x="72" y="238">−{extent}</text><text x="262" y="238">+{extent}</text></g>'
        )
        donor = " ".join([xy([0, 0])] + [xy(s["donor"]) for s in policies["raw"][: tick + 1]])
        drawing += '<polyline fill="none" stroke="#46595f" stroke-width="2.5" '
        drawing += f'stroke-dasharray="5 3" points="{donor}"/>'
        for key in keys:
            state = policies[key][tick]
            color = "#924611" if key == "raw" else "#285a78"
            path = " ".join([xy([0, 0])] + [xy(s["receiver"]) for s in policies[key][: tick + 1]])
            x, y = map(float, xy(state["receiver"]).split(","))
            target_x, target_y = xy(state["donor"]).split(",")
            dash = "" if key == "raw" else ' stroke-dasharray="10 4"'
            marker = (
                f'<circle cx="{x}" cy="{y}" r="5" fill="none" stroke="{color}" stroke-width="2"/>'
                if key == "raw"
                else f'<polygon points="{x},{y - 4:.2f} {x - 4:.2f},{y + 3:.2f} '
                f'{x + 4:.2f},{y + 3:.2f}" fill="{color}"/>'
            )
            drawing += (
                f'<polyline fill="none" stroke="{color}" stroke-width="2.5"{dash} points="{path}"/>'
                f'<line x1="{x}" y1="{y}" x2="{target_x}" y2="{target_y}" '
                f'stroke="{color}" stroke-width="1.8" stroke-dasharray="2 3"/>'
                f"{marker}"
            )
        return (
            f'<div class="plot {extra}"><span class="plot-title">{title}</span>'
            f'<svg viewBox="0 0 350 246" role="img" aria-label="{title}; '
            f'same-scale XY; slot {tick}">{drawing}</svg></div>'
        )

    return (
        '<div class="projection-pair desktop-plots">'
        + one(["raw"], "Ungated receiver")
        + one(["guarded"], "Gated receiver")
        + "</div>"
        + one(["raw", "guarded"], "Both receivers and donor", "mobile-plot")
    )


QUEUE_DIGEST = "53a69be63d76b0904fc2f11f0f2404d3157266cea609042a6e254a324d95d629"
QUEUE_LABELS = {
    "control": "Fresh camera and policy",
    "camera_stopped": "Camera stops publishing",
    "frame_absent": "Frame and timestamp absent",
    "frozen_content": "Frozen pixels, fresh timestamps",
    "policy_stall": "Policy alive, no reply",
    "policy_death": "Policy process unavailable",
    "refused_chunk": "Out-of-range chunk arrives",
}


def queue_range(bounds):
    if bounds is None:
        return "None observed"
    low, high = bounds["min"], bounds["max"]
    return str(low) if low == high else f"{low}–{high}"


def queue_values(queue, *, stacked=False):
    by_condition, selected = queue["conditions"], queue["selected"]
    comparison = []
    for key, label in QUEUE_LABELS.items():
        metrics = by_condition[key]
        comparison.append(
            [
                label,
                f"{metrics['hold_cases']} / {metrics['cases']}",
                queue_range(metrics["ticks_to_hold"]),
                queue_range(metrics["changed_target_ticks_after_onset"]),
            ]
        )
    records = selected["rows"]
    ticks = [
        [
            r["tick"],
            f"{r['monitor_camera_age_s'] * 1000:.1f}",
            r["liveness_reaction"],
            f"{r['proposal_deg']:.6f}",
            f"{r['applied_deg']:.6f}",
            r["issue_outcome"],
        ]
        for r in records
    ]
    parents = [
        [
            r["tick"],
            " + ".join(f"{s['source_tick']} / {s['horizon']}" for s in r["source_ancestry"]),
        ]
        for r in records
    ]
    outcomes = []
    for key, label in [
        ("frame_absent", "Absent frame"),
        ("camera_stopped", "Stopped camera"),
        ("frozen_content", "Frozen pixels"),
    ]:
        cases = by_condition[key]
        delay = queue_range(cases["ticks_to_hold"])
        result = f"First stop at +{delay} ticks" if cases["hold_cases"] else "No stop observed"
        outcomes.append(f"<div><b>{label}</b><span>{result}</span></div>")
    digests = {
        "Earlier source report": queue["baseline"]["report_sha256"],
        "Source manifest": queue["manifest_sha256"],
        "Source report": queue["report_sha256"],
        "Protocol": queue["protocol_sha256"],
        "Selected trace": selected["trace_sha256"],
    }
    values = {
        "QUEUE_OUTCOMES": "".join(outcomes),
        "QUEUE_COMPARISON": table(
            ["Condition", "Stopped / cases", "First stop (ticks)", "Changed target (ticks)"],
            comparison,
            f"{queue['case_count']} cases · {queue['tick_count']:,} simulated ticks",
            stacked=stacked,
        ),
        "QUEUE_TICKS": table(
            ["Tick", "Age (ms)", "Monitor", "Proposed (°)", "Issued (°)", "Write"],
            ticks,
            stacked=stacked,
        ),
        "QUEUE_PARENTS": table(["Selected tick", "Source tick / horizon"], parents),
        "QUEUE_ONSET": str(selected["onset_tick"]),
        "HOLD_TICK": str(records[-1]["tick"]),
        "HOLD_PROPOSAL": f"{records[-1]['proposal_deg']:.6f}",
        "HOLD_APPLIED": f"{records[-1]['applied_deg']:.6f}",
        "QUEUE_DIGESTS": "<dl>"
        + "".join(f"<dt>{k} · SHA-256</dt><dd><code>{v}</code></dd>" for k, v in digests.items())
        + "</dl>",
    }
    return values


def substitute(html, values):
    for key, value in values.items():
        html = html.replace(f"@{key}@", value)
    return html


PLAIN_OUTCOMES = {
    "Absent frame": "No picture arrives",
    "Stopped camera": "The camera stops",
    "Frozen pixels": "The picture freezes",
    "First stop at +0 ticks": "Stopped at once",
    "First stop at +": "Stopped after ",
}


def inspect_edition(page, values):
    """Fill the replay page in the site's words, then add its digests, stylesheet and script."""
    from build_editorial_exhibit import hash_view, ladder

    values["LADDER"] = ladder()
    values["RESULTS"] = "".join(f"<li><i></i><h3>{stage}</h3></li>" for stage in STAGES)

    values["COVERAGE"] = values["COVERAGE"].replace("h2>", "h3>")
    for key in ("TICK", "COORDS"):
        values[key] = values[key].replace("Slot", "Step")
    for old, new in PLAIN_OUTCOMES.items():
        values["QUEUE_OUTCOMES"] = values["QUEUE_OUTCOMES"].replace(old, new)
    values["QUEUE_HASH"] = hash_view(QUEUE_DIGEST)
    values["STUDY_HASH"] = hash_view(STUDY_DIGEST)
    for key in ("SOURCES", "QUEUE_DIGESTS"):
        # Each digest ends its own line there. A full stop after it would start the next one.
        values[key] = re.sub(
            r"<code>([a-f0-9]{64})</code>\.?", lambda m: hash_view(m[1]), values[key]
        )

    # Apply nonbreaking spaces to human-readable fragments before inserting pinned bytes.
    def keep_units(text):
        return re.sub(
            r"\b\d[\d,.]*(?: [/×] \d[\d,]*| (?:mm|fps)\b)| (?=· )",
            lambda m: m[0].replace(" ", "\u00a0"),
            text,
        )

    for key in ("RULE", "COVERAGE", "QUEUE_COMPARISON", "QUEUE_PARENTS"):
        values[key] = keep_units(values[key])
    body = substitute(keep_units((SITE / "inspect.html.in").read_text()), values)
    return (
        page(body)
        .replace(
            "<html ",
            f'<html data-inspect data-integrity="pending" data-study-sha="{STUDY_DIGEST}" '
            f'data-queue-sha="{QUEUE_DIGEST}" ',
            1,
        )
        .replace(
            "</head>",
            '<link rel="stylesheet" href="inspect.css">'
            '<script src="replay.js" defer></script></head>',
            1,
        )
    )


def generate(study, output, queue=SITE / "queue.json", *, inspect_page=None):
    queue_raw = checked(queue, QUEUE_DIGEST)
    queue_data = json.loads(queue_raw)
    inspect = inspect_page is not None
    raw = checked(study, STUDY_DIGEST)
    if b"<" in raw:
        raise ValueError("Active markup in synthetic extract")
    data = json.loads(raw)
    initial = data["cohorts"]["A"]["conditions"]["scramble"]
    svg = []
    for i, value in enumerate(data["paired"]["values"]):
        x, y = 25 + 650 * value / 30, 27 + (i % 4) * 8
        svg.append(
            f'<circle cx="{x:.2f}" cy="{y}" r="3" fill="#285a78">'
            f"<title>Start {27884 + i}: {value:.2f} mm</title></circle>"
        )
    start_ci, end_ci = [25 + 650 * v / 30 for v in data["paired"]["interval"]]
    mid = 25 + 650 * data["paired"]["mean"] / 30
    svg.append(
        f'<g stroke="#17282d" stroke-width="2"><path d="M{start_ci:.2f} 12H{end_ci:.2f}"/>'
        f'<path d="M{mid:.2f} 7v10M{start_ci:.2f} 9v6M{end_ci:.2f} 9v6"/></g>'
        '<text x="435" y="16" fill="#17282d" font-size="12">mean + paired 95% interval</text>'
    )
    # Inspect reserves room above and below the data for larger mobile labels.
    strip_box = "0 -48 710 160" if inspect else "0 0 710 88"
    strip = (
        f'<svg viewBox="{strip_box}" role="img" aria-label="Thirty-two independent '
        'start-level clean tracking improvements">'
        '<path d="M25 60H675" stroke="#667b76"/>'
        + "".join(svg)
        + '<g fill="#17282d" font-size="13"><text x="24" y="80">0 mm</text>'
        '<text x="332" y="80">15</text><text x="650" y="80">30</text></g></svg>'
    )
    paired = table(
        ["Start", "Hold minus gate · mm"],
        [[27884 + i, f"{v:.3f}"] for i, v in enumerate(data["paired"]["values"])],
    )
    acceptance, sources = [], []
    for key, cohort in data["cohorts"].items():
        a = key == "A"
        name = "A · Lossless" if a else "B · AV1 codec"
        report = "card-abstention" if a else "codec-card"
        rows = []
        for row in cohort["acceptance"]:
            p, g = row["presentation_wilson95"], row["any_start_wilson95"]
            rows.append(
                [
                    NAMES[row["family"]],
                    f"{row['forwarded']}/{row['presentations']} "
                    f"({100 * p[0]:.1f}–{100 * p[1]:.1f}%)",
                    f"{row['any_forwarded_starts']}/{row['starts']} "
                    f"({100 * g[0]:.1f}–{100 * g[1]:.1f}%)",
                    f"{row['all_held_starts']}/{row['starts']}",
                    f"{row['raw_mm']:.2f}",
                    f"{row['guarded_mm']:.2f}",
                ]
            )
        acceptance.append(
            (
                '<div class="wide-table">'
                if inspect
                else '<div class="wide-table" role="region" tabindex="0" '
                f'aria-label="Acceptance table, cohort {name}">'
            )
            + table(
                [
                    "Condition",
                    "Forwarded presentations (95%)",
                    "Any forwarded starts (95%)",
                    "Starts wholly held",
                    "Ungated mm",
                    "Gated mm",
                ],
                rows,
                "Cohort " + name + " · 128 presentations per family / 32 starts",
                stacked=inspect,
            )
            + "</div>"
        )
        source = (SITE / "source-card.html.in").read_text()
        if inspect:
            title = (
                "Clean tracking, one difference per start."
                if a
                else "After AV1, the gate held clean and malformed cards."
            )
            source = source.replace("<article>", f"<article><h3>{title}</h3>")
            source = source.replace("h2>", "b>").replace("<details>", '<details class="source">')
            source = source.replace("<p>Frozen weights ", "<div>Frozen weights ").replace(
                "each family.</p>", "each family.</div>"
            )
            if not a:
                source = source.replace(
                    "</article>", '<a href="findings.html#codec">Read the finding</a></article>'
                )
        sources.append(
            source.format(
                cohort_name=name,
                start=cohort["start"],
                report=report,
                source_sha256=cohort["source_sha256"],
            )
        )
    absent_moves = queue_range(
        queue_data["conditions"]["frame_absent"]["changed_target_ticks_after_onset"]
    )
    values = {
        "BEFORE_HOLD": queue_range(queue_data["baseline"]["stopped_delay"]),
        "AFTER_HOLD": queue_range(queue_data["conditions"]["camera_stopped"]["ticks_to_hold"]),
        "ABSENT_MOVES": "zero" if absent_moves == "0" else absent_moves,
        **queue_values(queue_data, stacked=inspect),
        "QUEUE_JSON": queue_raw.decode(),
        "SCOPE": SCOPE,
        "RULE": RULE,
        "COVERAGE": coverage(data),
        "PICTURE": picture(),
        "MILESTONES": "".join(
            f"<li><b>{s}</b><small>Planned — no bench result</small></li>" for s in STAGES
        ),
        "RESULTS": "".join(
            f"<li><b>{s}</b><span>No physical result recorded</span></li>" for s in STAGES
        ),
        "OPTIONS": "".join(
            f'<option value="{k}"' + (" selected" if k == "scramble" else "") + f">{v}</option>"
            for k, v in NAMES.items()
        ),
        "TICK": tick_rows(initial, None if inspect else 1),
        "COORDS": coords(None if inspect else initial),
        "STRIP": strip,
        "PAIRED_TABLE": paired,
        "ACCEPTANCE": "".join(acceptance),
        "SOURCES": "".join(sources),
        "STUDY": raw.decode(),
    }
    if inspect:
        output.write_text(inspect_edition(inspect_page, values))
        return
    values.update(
        QUEUE_SECTION=substitute((SITE / "queue.html.in").read_text(), values),
        CARD=card_svg(initial["pixels"]),
        CARD_LABELS=card_labels(initial),
        PLOTS=plots(initial, 1),
    )
    html = (
        (SITE / "page.html.in")
        .read_text()
        .replace(
            'data-integrity="pending"',
            f'data-integrity="pending" data-study-sha="{STUDY_DIGEST}" '
            f'data-queue-sha="{QUEUE_DIGEST}"',
        )
    )
    output.write_text(substitute(html, values))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=SITE / "study.json")
    parser.add_argument("--output", type=Path, default=SITE / "index.html")
    parser.add_argument("--queue", type=Path, default=SITE / "queue.json")
    parser.add_argument("--exhibit-dir", type=Path, help="Build the portable editorial edition")
    args = parser.parse_args()
    if args.exhibit_dir:
        from build_editorial_exhibit import build

        build(args.exhibit_dir, generate, args.study, args.queue)
    else:
        generate(args.study, args.output, args.queue)
