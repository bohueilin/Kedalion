from types import SimpleNamespace

from kedalion.sim.screened_park import screened_route


def test_intermediate_hold_suppresses_whole_write():
    def check(pose):
        return SimpleNamespace(response="HOLD" if pose["x"] == 0.5 else "OK")

    row = screened_route({"x": 0}, {"x": 1}, {"x": 0}, {"x": 1}, 9, check)
    assert (row["status"], row["issued"], row["last_pose"]) == ("REFUSED", 0, {"x": 0})


def test_slow_rechecks_reduced_step_and_shares_timeout_across_phases():
    def check(pose):
        return SimpleNamespace(response="SLOW")

    row = screened_route({"x": 0}, {"x": 1}, {"x": 0}, {"x": 1}, 4, check)
    assert (row["status"], row["issued"], row["last_pose"]) == ("TIMEOUT", 3, {"x": 0.5})
    assert row["samples"] == 24
