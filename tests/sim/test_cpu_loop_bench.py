"""CPU-only evidence must exercise the same cage, policy process and actuation clock."""

import json
from pathlib import Path

import pytest

from kedalion.bringup import rt_clock
from kedalion.sim import cpu_loop_bench
from kedalion.sim.cage import CageChecker

ROOT = Path(__file__).resolve().parents[2]


def test_short_cli_run_reports_both_cages_and_a_denied_policy(tmp_path, monkeypatch):
    checks = {False: 0, True: 0}
    original = CageChecker.check

    def count(self, q):
        checks[self.prefilter] += 1
        return original(self, q)

    monkeypatch.setattr(CageChecker, "check", count)
    monkeypatch.setattr(rt_clock, "time_constraint", lambda *args: False)
    out = tmp_path / "cpu.json"
    assert cpu_loop_bench.main(["--root", str(ROOT), "--smoke-ticks", "32", "--out", str(out)]) == 0
    report = json.loads(out.read_bytes())
    assert report["scope"] == "SIMULATION_ONLY" and report["sample"] == "SMOKE_ONLY"
    assert report["placeholder_transform"]["right_base_offset_m"] == [0.0, -0.4, 0.0]
    assert report["engine"]["mujoco_version"]
    assert {r["prefilter"] for r in report["runs"]} == {True, False}
    for run in report["runs"]:
        assert run["mach_time_constraint_granted"] is False
        assert run["ticks"] == 32 and run["played"] > 0
        # Chunk screening checks every future action, over and above per-dispatch checks.
        assert checks[run["prefilter"]] > run["played"]
        classes = run["classes"]
        assert set(classes) == {"plain", "arrival", "poll", "both"}
        assert classes["poll"]["n"] + classes["both"]["n"] == 2  # ticks 0, 30
        assert classes["arrival"]["n"] + classes["both"]["n"] > 0
        assert sum(v["n"] for v in classes.values()) == 32
        assert sum(run["unknown"].values()) == 0
        for row in classes.values():
            assert row["p99_ms"] >= 0 if row["n"] else row["p99_ms"] is None
    assert list(tmp_path.iterdir()) == [out]


@pytest.mark.parametrize("count", [0, -1, 10_000, 10_001])
def test_smoke_size_explicitly_shorter_than_the_full_bench(count, tmp_path):
    with pytest.raises(SystemExit):
        cpu_loop_bench.main(["--smoke-ticks", str(count), "--out", str(tmp_path / "report")])
    assert not list(tmp_path.iterdir())
