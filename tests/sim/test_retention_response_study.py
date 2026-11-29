import json

import pytest

from kedalion.sim import retention_response_study as study


def test_blind_program_matrix_has_all_source_bound_matched_pairs(tmp_path):
    out = tmp_path / "run"
    result = study.collect(
        out, worlds=("keeper", "coindexed_obstacle"), masses=(1,), clearances=(0.125,), starts=(0,)
    )
    assert result["native_trials"] == 18
    assert result["native_steps"] == 14400
    assert result["observer_presentations"] == 72
    assert result["paired_contrasts"] == 72
    public = [
        json.loads(line) for line in (out / "public_schedule.jsonl").read_bytes().splitlines()
    ]
    assert len({o["trial"] for o in public}) == 18
    assert not any(set(r) & {"world", "mechanism", "contact_mechanism", "geometry"} for r in public)
    assert len({o["signal"] for o in public}) < 18
    assert result["whole_signal_alias_pairs"]["keeper/coindexed_obstacle"]["equal"] == 9


def test_duplicate_schedule_or_missing_sibling_refuses_send_to_observer():
    rows = [
        dict(trial=str(i), block="g", turn=turn, load=load, signal="abc")
        for i, (turn, load) in enumerate((t, force) for t in (-90, 0, 90) for force in (0, 2, 4))
    ]
    study.check_schedule(rows)
    with pytest.raises(ValueError, match="schedule"):
        study.check_schedule(rows[:-1])
    with pytest.raises(ValueError, match="schedule"):
        study.check_schedule(rows[:-1] + [rows[0]])


def test_wrong_parent_report_refuses_before_output(tmp_path):
    p = tmp_path / "report.json"
    p.write_text("{}")
    out = tmp_path / "new"
    with pytest.raises(ValueError, match="parent"):
        study.generate(p, out)
    assert not out.exists()
