"""Deliberately shift the policy start relative to real simulated polls without relabeling ticks."""

import json
from pathlib import Path

import pytest

from kedalion.bringup.eval_bundle import rollout_timing
from kedalion.sim.cpu_loop_bench import main

ROOT = Path(__file__).resolve().parents[2]


def test_lead_in_ticks_are_observed_but_excluded_and_class_counts_rederive(tmp_path):
    out = tmp_path / "phase.json"
    assert (
        main(
            [
                "--root",
                str(ROOT),
                "--smoke-ticks",
                "32",
                "--lead-in-ticks",
                "5",
                "--retain-observations",
                "--out",
                str(out),
            ]
        )
        == 0
    )
    report = json.loads(out.read_bytes())
    assert report["sample"] == "SMOKE_ONLY"
    assert report["lead_in_ticks"] == 5
    for run in report["runs"]:
        observations = run["observations"]
        assert [row["tick"] for row in observations] == list(range(5, 37))
        assert [row["tick"] for row in observations if row["poll_attempted"]] == [30]
        assert observations[0]["refill_requested"] and observations[0]["chunk_arrived"] is False
        assert run["classes"] == rollout_timing(observations)["arrival"]["classes"]
        assert run["unknown"] == rollout_timing(observations)["arrival"]["unknown"]
        assert sum(cl["n"] for cl in run["classes"].values()) == 32


def test_negative_lead_in_refuses_before_running(tmp_path, capsys):
    out = tmp_path / "invalid"
    with pytest.raises(SystemExit) as exc:
        main(["--out", str(out), "--lead-in-ticks", "-1"])
    assert exc.value.code == 2
    assert "lead-in-ticks must be" in capsys.readouterr().err
    assert not out.exists()
