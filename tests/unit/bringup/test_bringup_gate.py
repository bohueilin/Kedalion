import shutil
from pathlib import Path

import pytest

from kedalion.bringup.gate import (
    EnergizeRefused,
    energize_refusals,
    require_energize,
    week0_status,
)
from kedalion.exit_criteria import ExitRecord, write_exit_record

REPO = Path(__file__).resolve().parents[3]


def record(criterion, measured, threshold=0.0, comparator="==", run_id="week0-run-1", **kw):
    return ExitRecord(
        criterion=criterion,
        threshold=threshold,
        unit="checks",
        label="computed test",
        measured_value=measured,
        run_id=run_id,
        sha256sums_digest="b" * 64,
        verifier_exit_code=0,
        comparator=comparator,
        **kw,
    )


@pytest.fixture
def root(tmp_path):
    (tmp_path / "configs" / "gates").mkdir(parents=True)
    shutil.copy(REPO / "configs/gates/week0.yaml", tmp_path / "configs/gates/week0.yaml")
    return tmp_path


def test_empty_gate_is_open_with_every_row_missing(root):
    closed, rows = week0_status(root)
    assert closed is False
    assert len(rows) == 18
    assert {row.status for row in rows} == {"MISSING"}


def test_gate_closes_only_when_every_row_passes(root):
    _, rows = week0_status(root)
    for row in rows:
        write_exit_record(root, record(row.criterion, 0.0))
    assert week0_status(root)[0] is True


def test_failed_row_keeps_gate_open(root):
    write_exit_record(root, record("week0-13-estop-latency", 140.0, 100.0, "<="))
    rows = {row.criterion: row for row in week0_status(root)[1]}
    assert rows["week0-13-estop-latency"].status == "FAIL"
    assert rows["week0-13-estop-latency"].closed is False


def test_energize_refused_without_human_and_estop(root):
    reasons = energize_refusals(root, "")
    assert reasons == [
        "no supervising human named (S11)",
        "week0-12-estop-checks: MISSING",
        "week0-13-estop-latency: MISSING",
        "week0-18-hb-relay-checks: MISSING",
        "week0-19-hb-relay-timeout: MISSING",
    ]
    with pytest.raises(EnergizeRefused, match="S11"):
        require_energize(root, None)


def test_energize_allowed_after_estop_rows_and_session_test(root, tmp_path_factory):
    write_exit_record(root, record("week0-12-estop-checks", 0.0))
    write_exit_record(root, record("week0-13-estop-latency", 62.0, 100.0, "<="))
    write_exit_record(root, record("week0-18-hb-relay-checks", 0.0))
    write_exit_record(root, record("week0-19-hb-relay-timeout", 11003.0, 10000.0, ">="))
    assert energize_refusals(root, "R. Roe") == []
    session = tmp_path_factory.mktemp("session")
    assert energize_refusals(root, "R. Roe", session, "sess-1") == [
        "session S2-01-estop-session: MISSING"
    ]
    write_exit_record(
        session,
        record("S2-01-estop-session", 0.0, run_id="sess-1", supervising_human="R. Roe"),
    )
    assert energize_refusals(root, "R. Roe", session, "sess-1") == []
    assert energize_refusals(root, "R. Roe", session, "sess-2") == [
        "session S2-01-estop-session: run_id sess-1 != sess-2"
    ]


@pytest.mark.parametrize("tier", ["block1", "acceptance"])
def test_block1_and_acceptance_require_all_week0_zone_and_current_session(root, tier):
    session = root / "session"
    reasons = energize_refusals(root, "R. Roe", session, "s1", tier=tier)
    assert any("week0-01" in r for r in reasons)
    assert any("S4-01-exclusion-zone" in r for r in reasons)
    assert any("S2-01" in r for r in reasons)
    assert any("block1-00-eem-freeze" in r for r in reasons) == (tier == "block1")
    for row in week0_status(root)[1]:
        write_exit_record(root, record(row.criterion, 0.0))
    write_exit_record(root, record("S4-01-exclusion-zone", 0.0, supervising_human="R. Roe"))
    write_exit_record(
        session, record("S2-01-estop-session", 0.0, run_id="s1", supervising_human="R. Roe")
    )
    if tier == "block1":
        assert "block1-00-eem-freeze: MISSING" in energize_refusals(
            root, "R. Roe", session, "s1", tier=tier
        )
        for prerequisite in ("block1-00a-pose-source-bench", "block1-00b-payload-gate"):
            write_exit_record(root, record(prerequisite, 0.0))
        write_exit_record(root, record("block1-00-eem-freeze", 0.0))
    assert energize_refusals(root, "R. Roe", session, "s1", tier=tier) == []
    assert energize_refusals(root, "R. Roe", session, "other", tier=tier)
    assert energize_refusals(root, "R. Roe", tier=tier)  # session cannot be omitted
