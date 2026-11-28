"""Verify action-source and denominator accounting, including planted replay substitutions."""

from dataclasses import replace

import numpy as np
import pytest

from kedalion.sim.imitation_feedback import analytic_command, rollout


def sample():
    from kedalion.sim.imitation_chunk_playback import ChunkIssue, ChunkUse

    ids = (40, 41)
    issues = []
    uses = []

    def policy(obs):
        tick = len(uses)
        h = tick % 3
        if not h:
            base = analytic_command(obs)
            raw = np.stack((base, base + 1, base + 2), axis=1)
            issues.append(ChunkIssue(tick, ids, obs.copy(), raw))
        uses.append(ChunkUse(tick, issues[-1].tick, h))
        return issues[-1].commands[:, h]

    trace = rollout(policy, ids, [[0.0, 50.0], [10.0, 42.0]], ticks=5, response=1, grid=[1, 1])
    return trace, issues, uses


def test_audits_each_applied_horizon_against_the_issuing_observation():
    from kedalion.sim.imitation_chunk_playback import playback_report

    trace, issues, uses = sample()
    got = playback_report(trace, issues, uses, chunk_size=3, n_action_steps=3)
    assert got["issued_chunks_per_episode"] == 2 and got["unused_final_slots_per_episode"] == 1
    assert got["applied_slots_per_coordinate"] == 10
    assert {h: v["applied_slots_per_coordinate"] for h, v in got["horizons"].items()} == {
        0: 4,
        1: 4,
        2: 2,
    }
    for h, v in got["horizons"].items():
        for coord in ("arm_deg", "jaw_percentage_points"):
            assert v[coord]["forecast_from_issue"]["mean_signed"] == pytest.approx(h, abs=1e-6)
            assert v[coord]["current_rule_error"]["mean_signed"] == pytest.approx(
                v[coord]["forecast_from_issue"]["mean_signed"]
                + v[coord]["observation_drift"]["mean_signed"]
            )
    assert got["horizons"][0]["arm_deg"]["observation_drift"]["mean_absolute"] == 0
    assert got["horizons"][2]["arm_deg"]["observation_drift"]["mean_absolute"] > 0


@pytest.mark.parametrize(
    "case,reason",
    [
        ("reuse", "horizon"),
        ("permuted", "horizon"),
        ("wrong_source", "issue tick"),
        ("stale", "issue observation"),
        ("stale_on_refill", "issue observation"),
        ("ids", "episode"),
        ("truncated_issue", "chunk shape"),
        ("missing_issue", "refill"),
        ("extra_issue", "refill"),
        ("trailing_uses", "per tick"),
        ("wrong_action", "command"),
    ],
)
def test_refuses_planted_substitutions_even_if_trajectory_shapes_match(case, reason):
    from kedalion.sim.imitation_chunk_playback import playback_report

    trace, issues, uses = sample()
    if case == "reuse":
        uses[1] = replace(uses[1], horizon=0)
    elif case == "permuted":
        uses[1], uses[2] = replace(uses[1], horizon=2), replace(uses[2], horizon=1)
    elif case == "wrong_source":
        uses[3] = replace(uses[3], issue_tick=0)
    elif case == "stale":
        issues[0] = replace(issues[0], observation=trace.observations[1])
    elif case == "stale_on_refill":
        issues[1] = replace(issues[1], observation=issues[0].observation)
    elif case == "ids":
        issues[0] = replace(issues[0], episode_ids=(41, 40))
    elif case == "truncated_issue":
        issues[1] = replace(issues[1], commands=issues[1].commands[:, :2])
    elif case == "missing_issue":
        issues.pop()
    elif case == "extra_issue":
        issues.append(issues[-1])
    elif case == "trailing_uses":
        uses.append(uses[-1])
    else:
        trace.commands[1, 0, 0] += 1
    with pytest.raises(ValueError, match=reason):
        playback_report(trace, issues, uses, chunk_size=3, n_action_steps=3)


def test_replan_issues_each_tick_and_reports_only_applied_horizons():
    from kedalion.sim.imitation_chunk_playback import ChunkIssue, ChunkUse, playback_report

    trace = rollout(analytic_command, [47], [[0.0, 50.0]], ticks=3, response=0.5, grid=[1, 1])
    issues = [
        ChunkIssue(t, (47,), obs, np.repeat(cmd[:, None, :], 3, axis=1))
        for t, (obs, cmd) in enumerate(zip(trace.observations, trace.commands, strict=True))
    ]
    uses = [ChunkUse(t, t, 0) for t in range(3)]
    report = playback_report(trace, issues, uses, chunk_size=3, n_action_steps=1)
    assert set(report["horizons"]) == {0}
    assert report["horizons"][0]["arm_deg"]["current_rule_error"]["mean_absolute"] == 0
    assert report["issued_chunks_per_episode"] == 3
    assert report["unused_final_slots_per_episode"] == 0
    assert report["predicted_slots_discarded_per_episode"] == 6
