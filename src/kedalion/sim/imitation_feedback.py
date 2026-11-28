"""Paired, two-coordinate feedback experiments on generated imitation policies."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np


@dataclass
class FeedbackTrace:
    episode_ids: tuple[int, ...]
    initial: np.ndarray
    response: float
    grid: np.ndarray
    observations: np.ndarray
    commands: np.ndarray
    post_state: np.ndarray


def analytic_command(observation: np.ndarray) -> np.ndarray:
    """The original generated label, computed from float32 input and rounded to float32."""
    arm, jaw = observation.astype(np.float64).T
    return np.column_stack(
        (0.8 * arm + 0.2 * (jaw - 50) + 3, 50 + 0.6 * (jaw - 50) - 0.2 * arm)
    ).astype(np.float32)


def rollout(
    policy: Callable[[np.ndarray], np.ndarray],
    episode_ids: Sequence[int],
    initial,
    *,
    ticks: int,
    response: float,
    grid,
) -> FeedbackTrace:
    """Apply one policy command to its own plant per tick across a batch of episodes."""
    ids = tuple(episode_ids)
    if not ids or len(set(ids)) != len(ids) or any(type(i) is not int for i in ids):
        raise ValueError("expected distinct integer episode IDs")
    initial = np.array(initial, dtype=np.float64, copy=True)
    if initial.shape != (len(ids), 2) or not np.isfinite(initial).all():
        raise ValueError("expected a finite pair of coordinates for every initial state")
    grid = np.array(grid, dtype=np.float64, copy=True)
    if grid.shape != (2,) or not np.isfinite(grid).all() or np.any(grid <= 0):
        raise ValueError("expected two positive finite observation grid steps")
    if type(ticks) is not int or ticks < 1 or not 0 < response <= 1:
        raise ValueError("expected positive ticks and plant response in (0, 1]")

    observations = np.empty((ticks, *initial.shape), dtype=np.float32)
    commands = np.empty_like(observations)
    post_state = np.empty_like(observations, dtype=np.float64)
    state = initial
    for tick in range(ticks):
        observations[tick] = np.rint(state / grid) * grid
        command = np.asarray(policy(observations[tick].copy()), dtype=np.float32)
        if command.shape != initial.shape or not np.isfinite(command).all():
            raise ValueError("policy must return a finite two-coordinate command per episode")
        commands[tick] = command
        state = state + response * (command - state)
        post_state[tick] = state
    return FeedbackTrace(ids, initial, response, grid, observations, commands, post_state)


def paired_metrics(candidate: FeedbackTrace, reference: FeedbackTrace) -> dict:
    """Pair each post-update state by episode and tick under the same plant."""
    if (
        candidate.episode_ids != reference.episode_ids
        or candidate.response != reference.response
        or not np.array_equal(candidate.grid, reference.grid)
        or not np.array_equal(candidate.initial, reference.initial)
        or candidate.post_state.shape != reference.post_state.shape
    ):
        raise ValueError(
            "trajectory comparison requires matched episode IDs, starts, plant and horizon"
        )
    errors = candidate.post_state - reference.post_state
    absolute = np.abs(errors)
    coordinates = ("arm_deg", "jaw_percentage_points")
    ticks, episodes, _ = errors.shape
    report = {
        "episodes": episodes,
        "ticks": ticks,
        "post_states_per_coordinate": ticks * episodes,
        "per_episode_mae": [
            {"episode_id": episode_id} | dict(zip(coordinates, mae.tolist(), strict=True))
            for episode_id, mae in zip(candidate.episode_ids, absolute.mean(axis=0), strict=True)
        ],
    }
    for k, coordinate in enumerate(coordinates):
        report[coordinate] = {
            "mae": float(absolute[:, :, k].mean()),
            "rmse": float(np.sqrt(np.square(errors[:, :, k]).mean())),
            "final_mae": float(absolute[-1, :, k].mean()),
            "max_abs": float(absolute[:, :, k].max()),
        }
    return report
