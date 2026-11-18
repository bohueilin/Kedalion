"""Table 9 free-space open-loop predictions with the inherited SO-101 actuators."""

from collections.abc import Mapping, Sequence

import mujoco
import numpy as np
from mujoco import rollout

from kedalion.sim.model import MOTORS, TIMESTEP_S, JointMapping, UnitMap, lerobot_to_model
from kedalion.sim.replay_residual_spec import BODY_KEYS

# Rollout buffer size is a memory allocation choice, independent of the scoring rules.
_BLOCK_STEPS = 1024
_NATIVE_STEP_LIMIT = int(np.iinfo(np.intc).max)  # MuJoCo's nstep is a C int.
_NS_PER_S = 10**9
_MODEL_HZ = round(1 / TIMESTEP_S)


def _grid_indices(rows: Sequence[Mapping], max_substeps: int):
    if not rows:
        raise ValueError("expected a nonempty replay segment")
    if type(max_substeps) is not int or max_substeps < 1:
        raise ValueError("max_substeps must be a positive integer work budget")
    reads, sends = [], []
    for row in rows:
        read, send = row["t_bus_read_end"], row["t_send_end"]
        if any(type(t) is not int or t < 0 for t in (read, send)):
            raise ValueError("replay stamps must be nonnegative integer nanoseconds")
        if send < read or (reads and (read <= reads[-1] or read < sends[-1])):
            raise ValueError("expected ordered read, send and subsequent read stamps")
        reads.append(read)
        sends.append(send)
    origin = reads[0]
    read_steps = [(t - origin) * _MODEL_HZ // _NS_PER_S for t in reads]
    last = read_steps[-1]
    if last > min(max_substeps, _NATIVE_STEP_LIMIT):
        raise ValueError(f"segment requires {last} substeps and exceeds the replay work budget")
    # Actions after the last observation cannot affect a prediction. Bound their index
    # before converting to machine integers, including a very late final send stamp.
    send_steps = [min(last + 1, -(-(t - origin) * _MODEL_HZ // _NS_PER_S)) for t in sends]
    return np.asarray(read_steps), np.asarray(send_steps)


def _unit_transforms(units):
    if set(units) != {"left", "right"} or any(u.status != "identified" for u in units.values()):
        raise ValueError("replay needs identified left and right unit maps")
    offsets, scales = [], []
    for arm in ("left", "right"):
        unit = units[arm]
        for motor in MOTORS[:-1]:
            joint = getattr(unit, motor)
            if joint.scale not in (-1, 1) or not np.isfinite(joint.offset_rad):
                raise ValueError(f"invalid {arm} {motor} scale or offset")
            offsets.append(joint.offset_rad)
            scales.append(joint.scale)
        ends = unit.gripper.model_rad_at_0, unit.gripper.model_rad_at_100
        if None in ends or not np.isfinite(ends).all() or ends[0] == ends[1]:
            raise ValueError(f"expected distinct finite {arm} gripper endpoints")
    return JointMapping.bimanual(units["left"], units["right"]), np.array(offsets), np.array(scales)


def predict_segment(
    model: mujoco.MjModel,
    mapping_by_arm: Mapping[str, UnitMap],
    rows: Sequence[Mapping],
    *,
    max_substeps: int = _NATIVE_STEP_LIMIT,
) -> list[dict[str, float]]:
    """Predict ten body joints in LeRobot degrees on the observation clock.

    Supply the pinned single-arm load_arm() model. Each arm evolves independently with
    its recorded jaw commands, with no object or other arm in its scene. Both arms
    start at the first read, at measured positions and zero velocity, holding that pose
    until the first send. A completed send becomes active at the next grid start at
    or after t_send_end. A read uses the most recent completed grid step at or before
    t_bus_read_end. Later observed positions never feed back into the plant.

    First-row predictions are initial conditions and should be excluded from RMS.
    The caller verifies each map's PASS evidence. max_substeps bounds computational
    work per segment; exceeding it refuses the complete segment.
    """
    if model.opt.timestep != TIMESTEP_S or not (
        model.nq == model.nv == model.nu == len(MOTORS)
        and all(model.joint(i).name == model.actuator(i).name == m for i, m in enumerate(MOTORS))
    ):
        raise ValueError("expected the Table 9 single-arm SO-101 model and pinned timestep")

    read_steps, send_steps = _grid_indices(rows, max_substeps)
    mapping, offsets, scales = _unit_transforms(mapping_by_arm)
    # Index zero is the initial hold. Index i+1 is the completed goal from row i.
    frames = [rows[0]["q_follower"], *(row["a_clamped"] for row in rows)]
    try:
        goals = np.stack([lerobot_to_model(frame, mapping) for frame in frames]).reshape(
            len(frames), 2, model.nu
        )
    except KeyError as exc:
        raise ValueError(f"incomplete replay frame: {exc}") from exc
    if not np.isfinite(goals).all():
        raise ValueError("replay inputs must yield finite joint values")

    predictions = np.empty((len(rows), 2, model.nq))
    predictions[read_steps == 0] = goals[0]
    physics = mujoco.mjtState.mjSTATE_FULLPHYSICS
    # Use one MjData per arm so qacc_warmstart survives each rollout block. Full
    # physics state alone omits this solver state. The control array never spans more
    # than one block, even for a recording with long gaps between samples.
    for arm in range(2):
        data = mujoco.MjData(model)
        data.qpos[:] = goals[0, arm]
        state = np.empty(mujoco.mj_stateSize(model, physics))
        mujoco.mj_getState(model, data, state, physics)
        last = int(read_steps[-1])
        for start in range(0, last, _BLOCK_STEPS):
            end = min(start + _BLOCK_STEPS, last)
            indices = np.searchsorted(send_steps, np.arange(start, end), side="right")
            states, _ = rollout.rollout(
                model,
                data,
                state,
                goals[indices, arm],
                initial_warmstart=data.qacc_warmstart.copy(),
            )
            samples = states[0]
            if (
                not np.isfinite(samples).all()
                or samples[0, 0] <= state[0]
                or np.any(np.diff(samples[:, 0]) <= 0)
                or data.warning.number.any()
            ):
                raise ValueError("MuJoCo rollout diverged or emitted a numerical warning")
            # samples[0] contains the state after the first complete step in this block.
            lo, hi = np.searchsorted(read_steps, [start, end], side="right")
            predictions[lo:hi, arm] = samples[read_steps[lo:hi] - start - 1, 1 : 1 + model.nq]
            state = samples[-1]

    body = predictions[:, :, :-1].reshape(len(rows), len(BODY_KEYS))
    degrees = np.rad2deg((body - offsets) / scales)
    if not np.isfinite(degrees).all():
        raise ValueError("predictions must be finite in LeRobot joint coordinates")
    return [dict(zip(BODY_KEYS, row, strict=True)) for row in degrees.tolist()]
