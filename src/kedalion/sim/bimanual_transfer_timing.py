"""Sim-only paired-command timing and world geometry at a synthetic jaw-opening event."""

import math

import mujoco
import numpy as np

from kedalion.sim.model import MOTORS

ARMS = ("left", "right")


def _first_movement(rows, arm, direction):
    index = ARMS.index(arm)
    for tick, row in enumerate(rows):
        if direction * (row["after"][index, 5] - row["before"][index, 5]) > 0:
            return tick
    raise ValueError(f"no requested {arm} jaw movement in the recorded horizon")


def simulate_exchange(
    body_start,
    body_target,
    *,
    donor: str,
    response,
    cadence: int,
    donor_open_tick: int,
    receiver_close_tick: int,
    ticks: int,
    grid_rad: float,
):
    """Issue the same quantized-observation controller to paired synthetic joint states.

    Body matrices use left then right, in the model's first five motor coordinates.
    Jaws start at model angles zero (donor) and pi/4 (receiver). Commands are piecewise
    constant between issues. All six angles per arm share its supplied plant response.
    """
    body_start = np.asarray(body_start, dtype=float)
    target = np.asarray(body_target, dtype=float)
    alpha = np.asarray(response, dtype=float)
    if (
        body_start.shape != (2, 5)
        or target.shape != (2, 5)
        or not np.isfinite(body_start).all()
        or not np.isfinite(target).all()
    ):
        raise ValueError("expected finite left and right five-joint matrices")
    if alpha.shape != (2,) or not np.all((0 < alpha) & (alpha <= 1)):
        raise ValueError("expected two plant response fractions in (0, 1]")
    if donor not in ARMS or not math.isfinite(grid_rad) or grid_rad <= 0:
        raise ValueError("expected a named donor and positive finite angular resolution")
    if (
        type(cadence) is not int
        or cadence < 1
        or type(ticks) is not int
        or ticks < 1
        or any(
            type(t) is not int or not 0 <= t < ticks for t in (donor_open_tick, receiver_close_tick)
        )
    ):
        raise ValueError("expected a positive cadence, horizon and events within the horizon")
    d = ARMS.index(donor)
    r = 1 - d
    receiver = ARMS[r]
    jaw = np.zeros(2)
    jaw[r] = math.pi / 4
    state = np.column_stack((body_start, jaw))
    rows = []
    for tick in range(ticks):
        observation = np.rint(state / grid_rad) * grid_rad
        if tick % cadence == 0:
            issue_tick = tick
            command = np.empty_like(state)
            command[:, :5] = observation[:, :5] + 0.5 * (target - observation[:, :5])
            command[d, 5] = math.pi / 4 if tick >= donor_open_tick else 0.0
            command[r, 5] = 0.0 if tick >= receiver_close_tick else math.pi / 4
        after = state + alpha[:, None] * (command - state)
        rows.append(
            dict(
                tick=tick,
                issue_tick=issue_tick,
                before=state,
                observation=observation,
                command=command,
                after=after,
            )
        )
        state = after
    opening = _first_movement(rows, donor, 1)
    closing = _first_movement(rows, receiver, -1)
    return {
        "donor": donor,
        "receiver": receiver,
        "donor_open_tick": opening,
        "donor_open_issue_tick": rows[opening]["issue_tick"],
        "receiver_close_tick": closing,
        "receiver_close_issue_tick": rows[closing]["issue_tick"],
        "onset_gap_ticks": opening - closing,
        "rows": rows,
    }


def world_points(model, radians):
    """Evaluate the named MuJoCo sites and sphere centres from actual model angles."""
    q = np.asarray(radians)
    if q.shape != (2, len(MOTORS)) or not np.isfinite(q).all():
        raise ValueError("expected two finite six-joint postures")
    data = mujoco.MjData(model)
    for i, arm in enumerate(ARMS):
        for j, name in enumerate(MOTORS):
            data.joint(f"{arm}_{name}").qpos[0] = q[i, j]
    mujoco.mj_forward(model, data)
    result = {}
    for arm in ARMS:
        points = {"gripperframe": data.site(f"{arm}_gripperframe").xpos.tolist()}
        for tip in ("fixed_jaw_sph_tip2", "moving_jaw_sph_tip2"):
            points[tip] = data.geom(f"{arm}_{tip}").xpos.tolist()
        result[arm] = points
    return result


def event_geometry(model, exchange):
    rows = exchange["rows"]
    donor = exchange["donor"]
    receiver = ARMS[1 - ARMS.index(donor)]
    opening = _first_movement(rows, donor, 1)
    closing = _first_movement(rows, receiver, -1)
    if (
        exchange["receiver"] != receiver
        or opening != exchange["donor_open_tick"]
        or closing != exchange["receiver_close_tick"]
        or exchange["onset_gap_ticks"] != opening - closing
        or rows[opening]["issue_tick"] != exchange["donor_open_issue_tick"]
        or rows[closing]["issue_tick"] != exchange["receiver_close_issue_tick"]
    ):
        raise ValueError("recorded movement events disagree with the paired trajectory")
    result = {}
    for time, key in (("pre", "before"), ("post", "after")):
        points = world_points(model, rows[opening][key])
        delta = np.subtract(
            points[donor]["moving_jaw_sph_tip2"], points[receiver]["moving_jaw_sph_tip2"]
        )
        result[time] = {
            "points_world_m": points,
            "donor_minus_receiver_moving_tip_m": delta.tolist(),
            "moving_tip_distance_m": float(np.linalg.norm(delta)),
            "left_minus_right_gripperframe_m": np.subtract(
                points["left"]["gripperframe"], points["right"]["gripperframe"]
            ).tolist(),
        }
    return result
