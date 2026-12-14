"""Project independently pinned retained inputs into public notebook cards."""

import argparse
import hashlib
import json
from datetime import datetime
from html import escape
from pathlib import Path

PINS = {
    "playback": (
        "Independent checkpoint readback",
        "c0d82962b75a200ee9a2864fb0f7cb59b4914433998e7e8403fb6b0785d2890a",
    ),
    "controls": (
        "Matched kinematic controls",
        "50d6b4d187083370840fb16ae3ff685f0ab1c7cd23692123bc853ea0d573c280",
    ),
    "codec": (
        "Decoded card confirmation",
        "e2a4acbb56e4bf9a76ac4dd211512377ba8203fe59906d6345d8b0a373a08565",
    ),
    "matrix": (
        "Feed fault matrix",
        "0fb18bb2cfb4f834507afc076a7b7fbc2eb3cc0e86e74045db6e01e8ce4e5aed",
    ),
    "recorder": (
        "Registered recorder measurement",
        "9e45c561c56e66b818e2415e196e0d37b7e290eb13bd869e33024508ae97b934",
    ),
    "recorder_report": (
        "Dated recorder decision",
        "3121077215cbf4488630083562dc4e8ec76bda3fb50c1df845ab752b761a17f9",
    ),
    "recorder_retained": (
        "Retained recorder attempts and shared-host exposure",
        "328d1d749556fc3779cf034bf0c512ec7af6b4260709e74d6f61eb111f87c8af",
    ),
    "before": (
        "Interrupted-save regression before repair",
        "2af3f5c7168da313fe7bae850997ed60dad6860a3b5b83829e973b81cef3234c",
    ),
    "after": (
        "Recorder dataset checks after repair · 21 passed",
        "ad2dc55cc7ae30e5f511b592e2a2432932bd15860d57b136de15f367f758f116",
    ),
    "protocol": (
        "Shutdown confirmation protocol",
        "f633c98514704cbb68b5f487b9c42f6fdd4d1e9f89d9209a008c7f1a059d8241",
    ),
    "ledger": (
        "Dated build ledger entry",
        "e4bec09e67fd1eae7625632720f7c7673961d54158502a8a34bbef61d07ce994",
    ),
}


def read_source(key, path):
    data = path.read_bytes()
    if key == "ledger":
        (data,) = [line for line in data.splitlines() if b"B complete:" in line]
    if hashlib.sha256(data).hexdigest() != PINS[key][1]:
        raise ValueError(f"Source digest mismatch for {key}")
    if key in {"ledger", "before", "after", "protocol", "recorder_report"}:
        return data.decode()
    return json.loads(data)


def card(key, title, question, method, result, interval, scope, limit, sources):
    return {
        "id": key,
        "title": title,
        "question": question,
        "method": method,
        "result": result,
        "interval": interval,
        "scope": scope,
        "limit": limit,
        "sources": [{"label": PINS[s][0], "sha256": PINS[s][1]} for s in sources],
    }


def export(paths):
    source = {key: read_source(key, paths[key]) for key in PINS}
    cards = []
    models = source["playback"]["arms"]
    losses = [
        all(
            case["minus_hold"]["losses"] == case["minus_hold"]["groups"]
            for case in model["cases"].values()
        )
        for model in models.values()
    ]
    queue = "confirmation-full-queue2"
    sample = models["broad-s1904"]["cases"][queue]["minus_hold"]
    lo, hi = sample["interval"]
    cards.append(
        card(
            "act",
            "Holding still beat every image policy",
            "Did a learned receiver track better than a stationary one?",
            "Score each frozen policy against holding position on the same signed starts.",
            f"{sum(losses)}/{len(models)} checkpoints lost on every one of "
            f"{sample['groups']} starts "
            "across the enrolled queue and response settings.",
            f"For one broad absolute checkpoint, mean excess error was {sample['delta']:.2f} mm "
            f"(paired 95% bootstrap interval {lo:.2f}–{hi:.2f} mm, full response, "
            "configured queue).",
            "Sim-only · relative movement",
            "Repeated conditions reuse the same starts. No grasp was evaluated.",
            ["playback"],
        )
    )
    teacher = source["controls"]["cases"]["confirmation-full-teacher"]
    held = source["controls"]["cases"]["confirmation-full-hold"]
    residual = [
        v["cases"][queue]["mean"] for k, v in models.items() if k.startswith("residual-broad")
    ]
    vals = [group["mm"] for group in teacher["per_group_next_mean_mm"]]
    cards.append(
        card(
            "geometry",
            "Geometry tracked the moving target more closely",
            "How much tracking error remained with access to model geometry?",
            "Compare whole-trajectory mean displacement error under full kinematic response.",
            f"Across {teacher['groups']} starts the geometry teacher averaged "
            f"{teacher['next_mean_mm']:.2f} mm, "
            f"holding averaged {held['next_mean_mm']:.2f} mm, and the broad residual ACT policies "
            f"averaged {min(residual):.2f}–{max(residual):.2f} mm across seeds.",
            f"Teacher range across starts {min(vals):.2f}–{max(vals):.2f} mm (observed range).",
            "Sim-only · free-space motion",
            "The teacher uses known geometry. This comparison measures neither "
            "contact nor transfer.",
            ["controls", "playback"],
        )
    )
    codec = source["codec"]["cells"]["decoded/guarded/clean"]
    lo, hi = codec["all_declined_wilson95"]
    cards.append(
        card(
            "codec",
            "AV1 broke the lossless image check",
            "Could the lossless gate still recognize clean cards after decoding?",
            "Pass decoded clean synthetic cards through the frozen pixel rule; count "
            "whole start groups.",
            "All clean cards were declined in "
            f"{codec['all_declined_groups']}/{len(codec['groups'])} groups "
            f"({codec['declined_presentations']} declined presentations).",
            f"Group-level Wilson 95% interval {lo:.1%}–{hi:.1%}.",
            "Sim-only · enrolled codec and crop",
            "Other codecs, cameras and classifiers require separate evidence.",
            ["codec"],
        )
    )
    conditions = source["matrix"]["conditions"]
    missing, frozen = conditions["frame_absent"], conditions["frozen_content"]
    cards.append(
        card(
            "faults",
            "A missing frame and a frozen picture look different to the monitor",
            "Which camera faults led the supervisor to hold?",
            "Inject absent and frozen-content frames at the registered positions in "
            "the feed fixture.",
            f"Absent frames triggered hold in {missing['hold_cases']}/{missing['cases']} cases. "
            f"Frozen content triggered hold in {frozen['hold_cases']}/{frozen['cases']} cases.",
            "Exact counts over a fixed fault matrix; no sampled-population interval.",
            "Software fixture · feed faults",
            "A fresh transport signal can carry stale imagery. Physical stopping "
            "distance was unmeasured.",
            ["matrix"],
        )
    )
    rec = source["recorder"]
    fallback = [
        c["outcome"]
        for c in rec["cells"]
        if c["qualified"]
        and c["case"]["exposure"] == "tier2_fallback"
        and c["case"]["arm"] == "stock"
    ]
    candidates = [
        c for c in rec["cells"] if c["qualified"] and c["case"]["arm"] == "absolute-time-constraint"
    ]
    passed = [c for c in candidates if c["outcome"]["clock_pass"] and c["outcome"]["storage_pass"]]
    level0 = sum(c["case"]["exposure"] == "level0" for c in passed)
    forced = sum(c["case"]["exposure"] == "tier2_fallback" for c in passed)
    errors = sum(c["exit"] != 0 for c in rec["cells"])
    retained = source["recorder_retained"]
    natural_attempts = [a for a in retained["attempts"] if a["natural_idle_at_boundaries"]]
    (natural,) = natural_attempts
    captured = natural["capture_receipt"]
    coverage = ", ".join(f"{o['started']}/{o['planned']}" for o in fallback)
    cards.append(
        card(
            "recorder",
            "The stock recorder missed starts in fallback runs",
            "Which timing and storage checks passed in the measured recorder matrix?",
            "Count started versus planned slots on the stock recorder; check the "
            "absolute-clock candidate separately.",
            f"Stock forced-tier-2 runs started {coverage} slots. The time-constraint "
            f"candidate passed both component checks in {len(passed)}/{len(candidates)} "
            f"qualified runs ({level0} level-0 and {forced} forced-tier runs). Runtime errors "
            f"ended {errors}/{len(rec['cells'])} selected cells. Eligible replacements: "
            f"{sum(rec['eligible'].values())}/{len(rec['eligible'])}. The candidate's "
            f"natural-idle attempt ({len(natural_attempts)}/{retained['attempt_count']} attempts) "
            f"started {captured['captured_slots']:,}/{captured['planned_slots']:,} slots; "
            "it was interrupted before scoring and excluded from the selected cells.",
            "Exact run counts; the repeated host blocks do not support a population interval.",
            "Fake-device recorder · shared Mac",
            "Other work shared the Mac. Neither stock control ran under natural idle; "
            "the registered positive control is missing. These runs cannot isolate "
            "a natural-idle effect or select a replacement.",
            ["recorder", "recorder_report", "recorder_retained"],
        )
    )
    if "test_interrupted_three_camera_save_preserves_indexed_prefix" not in source[
        "before"
    ] or not any(line.startswith("6 failed") for line in source["before"].splitlines()):
        raise ValueError("Interrupted-save regression absent")
    if (
        "passed" not in source["after"]
        or not any(line.startswith("21 passed") for line in source["after"].splitlines())
        or "unindexed tail" not in source["protocol"]
    ):
        raise ValueError("Missing repair evidence")
    cards.append(
        card(
            "shutdown",
            "After the repair, an interrupted save kept the indexed rows in every tested case",
            "Can a reader reopen already indexed data after a later save is interrupted?",
            "Interrupt recording at three save points in a software test, then reopen the "
            "indexed rows with the dataset reader.",
            "Before the repair, 6 of 6 interrupted-save cases failed. After it, cleanup checks "
            "the metadata boundary, removes the unindexed data tail and keeps a recovery marker "
            "when unresolved. All 21 checks in the after-repair run passed.",
            "Deterministic regression checks; no physical outcome or population interval.",
            "Software regression test · dataset cleanup on the host",
            "Register confirmation and independent physical cut observation remain "
            "separate requirements.",
            ["before", "after", "protocol"],
        )
    )
    return {
        "cards": cards,
        "recorder_decision_date": datetime.strptime(
            source["recorder_report"].splitlines()[0], "# Recorder decision · %B %d, %Y"
        )
        .date()
        .isoformat(),
        "correction_date": source["ledger"].split("T")[0].removeprefix("- "),
        "correction_source": {"label": PINS["ledger"][0], "sha256": PINS["ledger"][1]},
    }


def render_findings(data):
    parts = []
    for item in data["cards"]:
        key = escape(item["id"], quote=True)
        parts.append(f'<article id="{key}"><h2>{escape(item["title"])}</h2>')
        for field in ("question", "method", "result", "interval", "scope", "limit"):
            parts.append(f"<p><strong>{field.title()}</strong> {escape(item[field])}</p>")
        parts.append(f'<a href="#source-{key}">View source card</a></article>')
    parts.append("<section><h2>Source cards</h2>")
    for item in data["cards"]:
        parts.append(f'<article id="source-{escape(item["id"])}"><h3>{escape(item["title"])}</h3>')
        for source in item["sources"]:
            label = source["label"]
            if label == PINS["protocol"][0]:
                kind = "protocol"
            elif label in (PINS["before"][0], PINS["after"][0]):
                kind = "test log"
            elif label == PINS["recorder_retained"][0]:
                kind = "derived inventory"
            else:
                kind = "report"
            parts.append(
                f"<p>{escape(source['label'])} · Retained locally. SHA-256 of "
                f"original {kind} bytes "
                f"<code>{source['sha256']}</code>. "
                '<a href="exhibit_evidence.json">Included notebook extract (separate bytes)</a></p>'
            )
        parts.append("</article>")
    return "".join(parts) + "</section>"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("sources", nargs="+", metavar="KEY=FILE", help=", ".join(PINS))
    args = cli.parse_args()
    paths = {key: Path(value) for key, value in (arg.split("=", 1) for arg in args.sources)}
    args.output.write_text(json.dumps(export(paths), indent=2, ensure_ascii=False) + "\n")
