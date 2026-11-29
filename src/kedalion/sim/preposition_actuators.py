"""Matched command tapes for native-actuator and exact-coordinate model playback."""

from dataclasses import dataclass

import mujoco
import numpy as np


@dataclass(frozen=True)
class GeometrySample:
    response: str
    minimum_m: tuple
    native_counts: tuple
    cage_pairs: tuple
    contact_pairs: tuple

    @property
    def denied(self):
        return self.response == "HOLD" or any(self.native_counts)


def command_tape(model_path, ticks_per_segment, dwell_ticks):
    """Interpolate outbound, dwell at the exact terminal, then return in reversed order."""
    q = np.asarray(model_path, dtype=float)
    if (
        q.ndim != 2
        or len(q) < 2
        or not np.isfinite(q).all()
        or type(ticks_per_segment) is not int
        or ticks_per_segment < 1
        or type(dwell_ticks) is not int
        or dwell_ticks < 0
    ):
        raise ValueError("expected a finite model path and integer command counts")
    outbound = np.vstack(
        [np.linspace(a, b, ticks_per_segment + 1)[1:] for a, b in zip(q[:-1], q[1:], strict=True)]
    )
    reverse = np.concatenate((outbound[-2::-1], q[:1]))
    goals = np.concatenate((outbound, np.repeat(q[-1:], dwell_ticks, axis=0), reverse))
    return goals, np.repeat(
        np.array([0, 1, 2], dtype=np.int8), [len(outbound), dwell_ticks, len(reverse)]
    )


def follow(model, initial, goals, plant, substeps, monitor):
    """Stop on the first denied present, proposed or integrated pose. Store all issued goals."""
    inputs = np.asarray(goals, dtype=float)
    start = np.asarray(initial, dtype=float)
    if (
        model.nq != model.nv
        or model.nq != model.nu
        or not np.array_equal(model.actuator_trnid[:, 0], np.arange(model.nu))
        or not np.all(model.actuator_trntype == int(mujoco.mjtTrn.mjTRN_JOINT))
        or inputs.ndim != 2
        or inputs.shape[1] != model.nu
        or not len(inputs)
        or not np.isfinite(inputs).all()
        or start.shape != (model.nq,)
        or not np.isfinite(start).all()
        or plant not in {"kinematic", "actuated"}
        or type(substeps) is not int
        or substeps < 1
    ):
        raise ValueError(
            "expected complete finite coordinates and one joint transmission per coordinate"
        )
    if (
        not np.all(model.actuator_dyntype == int(mujoco.mjtDyn.mjDYN_NONE))
        or not np.all(model.actuator_gaintype == int(mujoco.mjtGain.mjGAIN_FIXED))
        or not np.all(model.actuator_biastype == int(mujoco.mjtBias.mjBIAS_AFFINE))
        or not np.all(model.actuator_gainprm[:, 0] > 0)
        or not np.array_equal(model.actuator_biasprm[:, 1], -model.actuator_gainprm[:, 0])
        or np.any(model.actuator_biasprm[:, 0] != 0)
        or np.any(model.actuator_biasprm[:, 2] > 0)
        or np.any(model.actuator_gear[:, 0] != 1)
        or np.any(model.actuator_gear[:, 1:] != 0)
    ):
        raise ValueError("requires unit-gear direct position actuators")
    limits = model.actuator_ctrlrange.copy()
    limits[model.actuator_ctrllimited == 0] = [-np.inf, np.inf]
    effective = np.clip(inputs, *limits.T)
    d = mujoco.MjData(model)
    d.qpos[:] = start
    d.ctrl[:] = np.clip(start, *limits.T)
    mujoco.mj_forward(model, d)
    state = monitor(start, nominal=plant == "kinematic")
    capacity = 1 + len(inputs) * substeps
    tr = {
        "qpos": np.empty((capacity, model.nq)),
        "qvel": np.empty((capacity, model.nv)),
        "actuator_force": np.empty((capacity, model.nu)),
        "minimum_m": np.empty((capacity, 4)),
        "native_count": np.empty((capacity, 3), dtype=np.uint16),
        "response": np.empty(capacity, dtype=np.uint8),
        "command": np.empty(capacity, dtype=np.int32),
        "substep": np.empty(capacity, dtype=np.int16),
    }
    responses = {"OK": 0, "SLOW": 1, "HOLD": 2}
    observed = 0
    issued = 0

    def append(command, sub, q, v, force, sample):
        nonlocal observed
        tr["qpos"][observed] = q
        tr["qvel"][observed] = v
        tr["actuator_force"][observed] = force
        tr["minimum_m"][observed] = sample.minimum_m
        tr["native_count"][observed] = sample.native_counts
        tr["response"][observed] = responses[sample.response]
        tr["command"][observed] = command
        tr["substep"][observed] = sub
        observed += 1

    def finish(reason, command, sub, sample):
        kept = {k: v[:observed].copy() for k, v in tr.items()}
        kept["effective_goals"] = effective[:issued].copy()
        return kept, {
            "reason": reason,
            "command": int(command),
            "substep": int(sub),
            "issued_commands": issued,
            "response": sample.response,
            "cage_pairs": list(sample.cage_pairs),
            "native_counts": list(sample.native_counts),
            "contacts": list(sample.contact_pairs),
            "minimum_m": list(sample.minimum_m),
        }

    zeros = np.zeros(model.nu)
    append(-1, 0, start, d.qvel, d.actuator_force if plant == "actuated" else zeros, state)
    if state.denied:
        return finish("initial_actual", -1, 0, state)
    for command, goal in enumerate(effective):
        # The previous post-step observation is the current observation for this write.
        candidate = monitor(goal, nominal=True)
        if candidate.denied:
            return finish("proposed_goal", command, 0, candidate)
        issued += 1
        previous = d.qpos.copy()
        d.ctrl[:] = goal
        for sub in range(1, substeps + 1):
            if plant == "actuated":
                mujoco.mj_step(model, d)
                state = monitor(d.qpos, nominal=False)
                force = d.actuator_force
            else:
                d.qpos[:] = (
                    goal if sub == substeps else previous + (goal - previous) * (sub / substeps)
                )
                d.qvel[:] = (goal - previous) / (substeps * model.opt.timestep)
                state = candidate if sub == substeps else monitor(d.qpos, nominal=True)
                force = zeros
            append(command, sub, d.qpos, d.qvel, force, state)
            if state.denied:
                return finish("post_substep", command, sub, state)
    return finish("completed", len(inputs) - 1, substeps, state)
