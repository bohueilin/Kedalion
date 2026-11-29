"""Verify that the portable design packet leads a reviewer back to the plotted evidence."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BRIEF = ROOT / "docs/design/website-design-review.md"


def test_design_packet_source_links_travel_with_the_repository():
    body = BRIEF.read_text()
    targets = re.findall(r"\[[^\[\]]+\]\(([^)]+)\)", body)
    local = []
    for target in targets:
        name = target.partition("#")[0]
        if not name:
            continue
        path = (BRIEF.parent / name).resolve()
        assert path.is_relative_to(ROOT) and path.is_file(), target
        local.append(path.relative_to(ROOT).as_posix())
    assert {
        "docs/plans/2026-11-03-manipulation-lab-design.md",
        "docs/trust-boundary.md",
        "docs/protocols/card-abstention-results.md",
        "third_party/menagerie/robotstudio_so101/PROVENANCE.md",
    } <= set(local)


def test_featured_chart_rows_and_report_pin_match_the_source_study():
    (block,) = re.findall(r"^```json\n(.+?)\n```$", BRIEF.read_text(), re.MULTILINE | re.DOTALL)
    chart = json.loads(block)
    source = (BRIEF.parent / chart["source"]).read_text()
    assert chart["source_report_sha256"] in source
    assert len(chart["source_report_sha256"]) == 64
    source_rows = {}
    for line in source.splitlines():
        if line.startswith("| ") and " / " in line:
            cells = [field.strip() for field in line.strip("|").split("|")]
            if re.fullmatch(r"\d+/\d+", cells[1]):
                issued, total = map(int, cells[1].split("/"))
                raw, guarded = map(float, cells[3].split("/"))
                source_rows[cells[0]] = [issued, total, raw, guarded]
    examples = {row[0]: row[1:] for row in chart["rows"]}
    assert {"Clean", "Scrambled ink", "Opposite valid instruction"} <= examples.keys()
    for condition, data in examples.items():
        assert source_rows[condition] == data
