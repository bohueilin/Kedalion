import hashlib
from collections import Counter
from datetime import UTC, datetime

import pytest

from kedalion.bringup.evaluation import (
    COMMISSIONING_RECORDS,
    Outcome,
    arming_failures,
    assign_aliases,
    draw_schedule,
    stage_summary,
)
from kedalion.exit_criteria import ExitRecord, write_exit_record

ICS = [f"ic-{k:02d}" for k in range(20)]


def test_schedule_is_seeded_balanced_and_abba():
    slots = draw_schedule(ICS, ["alias-a", "alias-b"], 30, seed=7)
    assert slots == draw_schedule(ICS, ["alias-a", "alias-b"], 30, seed=7)
    assert Counter(s.alias for s in slots) == {"alias-a": 30, "alias-b": 30}
    first = slots[0].alias
    seq = [s.alias == first for s in slots[:8]]
    assert seq == [True, False, False, True, False, True, True, False]
    assert all(slots[2 * b].ic_id == slots[2 * b + 1].ic_id for b in range(30))
    assert Counter(s.ic_id for s in slots[::2])["ic-00"] in (1, 2)


def test_assign_aliases_is_a_seeded_permutation():
    mapping = assign_aliases(["d1", "d1"], seed=3)
    assert sorted(mapping) == ["alias-a", "alias-b"] and set(mapping.values()) == {"d1"}


def pass_record(criterion, run_id):
    return ExitRecord(
        criterion=criterion,
        threshold=0.0,
        unit="failed checks",
        label="computed test",
        measured_value=0.0,
        run_id=run_id,
        sha256sums_digest="c" * 64,
        verifier_exit_code=0,
        comparator="==",
        supervising_human="R. Roe",
    )


HW = {
    "issued_by": "owner",
    "operator": "op",
    "supervising_human": "R. Roe",
    "issued_at": "2026-12-01T09:00:00Z",
    "expires_at": "2026-12-01T15:00:00Z",
    "task": "task1",
    "ic_set": ["ic-00"],
    "checkpoint_digest": "d" * 64,
}


def test_arming_guards(tmp_path):
    session, repo = tmp_path / "session", tmp_path / "repo"
    spec = tmp_path / "spec.json"
    spec.write_bytes(b'{"experiment_id":"stage-a"}')
    kwargs = {
        "session_dir": session,
        "session_id": "sess-1",
        "promotion_verdict": "NOT_PROVEN",
        "hw_session": None,
        "cage_acceptance_root": repo,
        "spec_path": spec,
        "spec_sha256": "0" * 64,
        "checkpoint_digest": "d" * 64,
        "task": "task1",
        "ic_id": "ic-00",
        "supervising_human": "R. Roe",
        "now": datetime(2026, 12, 1, 12, tzinfo=UTC),
    }
    failures = arming_failures(**kwargs)
    assert len(failures) == 7 + len(COMMISSIONING_RECORDS)
    for criterion in (
        "S2-01-estop-session",
        "S7-01-register-readback",
        "8e-row4-01-deadline-watchdog",
        "8e-row5-01-camera-freeze",
    ):
        write_exit_record(session, pass_record(criterion, "sess-1"))
    for criterion in COMMISSIONING_RECORDS:
        write_exit_record(repo, pass_record(criterion, "block1-commissioning-1"))
    kwargs.update(
        promotion_verdict="CONDITIONAL",
        hw_session=HW,
        spec_sha256=hashlib.sha256(spec.read_bytes()).hexdigest(),
    )
    assert arming_failures(**kwargs) == []
    assert arming_failures(**{**kwargs, "session_id": "sess-2"})[0].startswith("estop_this_session")


def test_hw_session_expired_authorization_is_refused(tmp_path):
    session = tmp_path / "session"
    for criterion in (
        "S2-01-estop-session",
        "S7-01-register-readback",
        "8e-row4-01-deadline-watchdog",
        "8e-row5-01-camera-freeze",
    ):
        write_exit_record(session, pass_record(criterion, "sess-1"))
    for criterion in COMMISSIONING_RECORDS:
        write_exit_record(tmp_path, pass_record(criterion, "commissioning"))
    spec = tmp_path / "spec.json"
    spec.write_text("{}")
    failures = arming_failures(
        session_dir=session,
        session_id="sess-1",
        promotion_verdict="PROVEN",
        hw_session={
            **HW,
            "issued_at": "2000-01-01T09:00:00Z",
            "expires_at": "2000-01-01T15:00:00Z",
        },
        cage_acceptance_root=tmp_path,
        spec_path=spec,
        spec_sha256=hashlib.sha256(spec.read_bytes()).hexdigest(),
        checkpoint_digest="d" * 64,
        task="task1",
        ic_id="ic-00",
        supervising_human="R. Roe",
        now=datetime(2026, 12, 1, 12, tzinfo=UTC),
    )
    assert any("HW_SESSION" in failure for failure in failures)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("issued_at", "2026-12-01T13:00:00Z"),
        ("expires_at", "2026-12-01T12:00:00Z"),
        ("issued_at", "2026-99-01T09:00:00Z"),
        ("checkpoint_digest", "e" * 64),
        ("task", "task2"),
        ("ic_set", ["ic-01"]),
        ("supervising_human", "Another human"),
    ],
)
def test_hw_session_time_and_scope_must_match(field, value):
    from kedalion.bringup.evaluation import hw_session_failure

    assert hw_session_failure(
        {**HW, field: value},
        checkpoint_digest="d" * 64,
        task="task1",
        ic_id="ic-00",
        supervising_human="R. Roe",
        now=datetime(2026, 12, 1, 12, tzinfo=UTC),
    )


def test_stage_summary_counts_interventions_as_failures():
    outcomes = [
        Outcome(k, "alias-a", success=k < 28, intervened=k == 0, fault=False, timed_out=False)
        for k in range(30)
    ]
    summary = stage_summary(outcomes, 30)
    assert (summary["k"], summary["n"], summary["intervened"]) == (27, 30, 1)
    assert [round(x, 3) for x in summary["wilson95"]] == [0.744, 0.965]
    with pytest.raises(ValueError, match="exactly 30"):
        stage_summary(outcomes[:29], 30)
