"""Audit which forecast from a synthetic policy supplied each applied command."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from kedalion.sim.imitation_feedback import FeedbackTrace, analytic_command


@dataclass
class ChunkIssue:
    tick: int
    episode_ids: tuple[int, ...]
    observation: np.ndarray
    commands: np.ndarray


@dataclass(frozen=True)
class ChunkUse:
    tick: int
    issue_tick: int
    horizon: int


def playback_report(
    trace: FeedbackTrace,
    issues: Sequence[ChunkIssue],
    uses: Sequence[ChunkUse],
    *,
    chunk_size: int,
    n_action_steps: int,
) -> dict:
    """Check each issue/use against the actual trajectory and split its command error."""
    if (
        type(chunk_size) is not int
        or type(n_action_steps) is not int
        or not 1 <= n_action_steps <= chunk_size
    ):
        raise ValueError("need a positive playback length within the returned chunk")
    ticks, episodes, coordinates = trace.commands.shape
    refill_ticks = range(0, ticks, n_action_steps)
    if [i.tick for i in issues] != list(refill_ticks):
        raise ValueError("expected exactly one fresh chunk for each refill tick")
    if [u.tick for u in uses] != list(range(ticks)):
        raise ValueError("expected exactly one applied action per tick")
    for issue in issues:
        if issue.episode_ids != trace.episode_ids:
            raise ValueError("issue episode IDs do not match the ordered trajectory batch")
        if not np.array_equal(issue.observation, trace.observations[issue.tick]):
            raise ValueError("issue observation differs from the observed state at query")
        if (
            issue.commands.shape != (episodes, chunk_size, coordinates)
            or not np.isfinite(issue.commands).all()
        ):
            raise ValueError("unexpected chunk shape or nonfinite forecast")

    forecast_errors = np.empty_like(trace.commands, dtype=np.float64)
    drifts = np.empty_like(forecast_errors)
    current_errors = np.empty_like(forecast_errors)
    for tick, use in enumerate(uses):
        index, horizon = divmod(tick, n_action_steps)
        issue = issues[index]
        if use.issue_tick != issue.tick:
            raise ValueError("applied action names the wrong issue tick")
        if use.horizon != horizon:
            raise ValueError("applied action names the wrong horizon")
        applied = trace.commands[tick].astype(np.float64)
        if not np.array_equal(applied, issue.commands[:, horizon]):
            raise ValueError("applied command differs from the named forecast")
        at_issue = analytic_command(issue.observation).astype(np.float64)
        now = analytic_command(trace.observations[tick]).astype(np.float64)
        forecast_errors[tick] = applied - at_issue
        drifts[tick] = at_issue - now
        current_errors[tick] = applied - now

    horizons = {}
    for horizon in range(min(n_action_steps, ticks)):
        mask = slice(horizon, ticks, n_action_steps)
        summary = {
            "applied_slots_per_coordinate": len(range(horizon, ticks, n_action_steps)) * episodes
        }
        for k, coordinate in enumerate(("arm_deg", "jaw_percentage_points")):
            summary[coordinate] = {}
            for term, values in (
                ("forecast_from_issue", forecast_errors),
                ("observation_drift", drifts),
                ("current_rule_error", current_errors),
            ):
                selected = values[mask, :, k]
                summary[coordinate][term] = {
                    "mean_signed": float(selected.mean()),
                    "mean_absolute": float(np.abs(selected).mean()),
                }
        horizons[horizon] = summary
    return {
        "issued_chunks_per_episode": len(issues),
        "applied_slots_per_coordinate": ticks * episodes,
        "unused_final_slots_per_episode": len(issues) * n_action_steps - ticks,
        "predicted_slots_discarded_per_episode": len(issues) * chunk_size - ticks,
        "horizons": horizons,
    }
