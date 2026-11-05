"""Owner documentation must preserve the explicit review decisions and handoff boundaries."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_collection_documents_latched_bus_loss_and_saturation():
    text = (ROOT / "docs/protocols/collection-sop.md").read_text()
    assert "after LeRobot's one retry" in text
    assert "writes no further goals" in text
    assert "TELEOP and SHADOW" in text
    assert "more than 15 clamped ticks in 1 s" in text
    assert "10 consecutive" in text and "non-decreasing gap" in text
    assert "row-2" in text


def test_plan_index_identifies_superseded_code_and_run3_only_tasks():
    text = (ROOT / "docs/plans/2026-11-04-kedalion-plan-index.md").read_text()
    notice = text[:2500]
    assert "IMPLEMENTATION_NOTES.md" in notice
    assert "superseded" in notice
    for task in ("5.2", "5.5", "5.10", "6.11", "7.49", "7.50"):
        assert task in notice
    assert "corrected G7" in notice and "Run 3" in notice


def test_owner_hardware_artifacts_have_fields_and_wiring_skeletons():
    bom = (ROOT / "hardware/bom/README.md").read_text()
    wiring = (ROOT / "hardware/wiring/README.md").read_text()
    for field in ("Part", "Quantity", "Source", "Date", "Price", "Lead time"):
        assert field in bom
    for text in (bom, wiring):
        assert "Owner to complete" in text and "unverified" in text
    for part in (
        "mushroom",
        "self-holding",
        "ARM",
        "D-08",
        "monitoring contact",
        "servo 1",
        "servo 4",
        "5 A",
        "S14",
        "S1",
    ):
        assert part in wiring
    assert wiring.count("```mermaid") == 2
    assert "Table 8a" in wiring and "Table 1.15" in wiring


def test_row6_table_uses_the_external_inline_disconnect():
    text = (ROOT / "docs/protocols/commissioning.md").read_text()
    row = next(line for line in text.splitlines() if line.startswith("| `8e-row6-"))
    assert "inline disconnect" in row and "outside the 0.55 m" in row
    assert "20 sessions" in row and "unverified" in row
