"""Compare controllers on the pinned two-arm model with its position actuators."""

from __future__ import annotations

import math

import mujoco
import numpy as np

from kedalion.sim.bimanual_alignment import _groups
from kedalion.sim.model import MOTORS, TIMESTEP_S, bimanual_model
from kedalion.sim.relative_motion import RelativeMotionPlant, score, teacher_increment

REGIMES = ("stock", "gravity_only", "no_gravity_contact")
CONTACT_CLASSES = ("table", "interarm", "within_arm")


class UnfinishedDynamics(ValueError):
    """The requested whole-group simulation encountered a native numerical warning."""


class ActuatorStudy:
    """Own one synthetic model and advance independent physical state for every pose twin."""

    def __init__(self, model, regime):
        if regime not in REGIMES:
            raise ValueError("unknown synthetic dynamics regime")
        names = [side + "_" + motor for side in ("left", "right") for motor in MOTORS]
        if model.opt.timestep != TIMESTEP_S or not (model.nq == model.nv == model.nu == 12):
            raise ValueError("expected the pinned 12-joint, 1/300 s source model")
        for i, name in enumerate(names):
            if (
                model.joint(i).name != name
                or model.actuator(i).name != name
                or model.actuator_trnid[i, 0] != i
                or model.actuator_trntype[i] != mujoco.mjtTrn.mjTRN_JOINT
                or model.jnt_qposadr[i] != i
                or model.jnt_dofadr[i] != i
            ):
                raise ValueError("unexpected named joint or actuator transmission")
        self.model = model
        self.geometry = RelativeMotionPlant(model)
        self.regime = regime
        if regime != "stock":
            model.opt.disableflags |= mujoco.mjtDisableBit.mjDSBL_CONTACT
        if regime == "no_gravity_contact":
            model.opt.gravity[:] = 0
        self._left = model.site("left_gripperframe").id
        self._right = model.site("right_gripperframe").id
        self._table = model.geom("table").id
        self._root = model.body_rootid[model.geom_bodyid]
        self._jac = np.zeros((3, model.nv))

    @classmethod
    def from_xml(cls, path, regime="stock"):
        return cls(bimanual_model(path, (0, -0.4, 0)), regime)

    def _sample(self, data):
        left = np.stack([d.site_xpos[self._left] for d in data])
        right = np.stack([d.site_xpos[self._right] for d in data])
        return np.stack([d.qpos for d in data]), left, right

    def _contacts(self, data):
        counts = np.zeros((len(data), len(CONTACT_CLASSES)), dtype=np.int64)
        for i, d in enumerate(data):
            for contact in d.contact:
                a, b = contact.geom
                if a == self._table or b == self._table:
                    counts[i, 0] += 1
                elif self._root[a] != self._root[b]:
                    counts[i, 1] += 1
                else:
                    counts[i, 2] += 1
        return counts

    def _teacher(self, data, error):
        commands = []
        for d, e in zip(data, error, strict=True):
            mujoco.mj_jacSite(self.model, d, self._jac, None, self._right)
            commands.append(teacher_increment(self._jac[:, 6:9], e))
        return np.stack(commands)

    def rollout(self, group_ids, policy, *, ticks=32):
        ids = _groups(group_ids)
        if type(ticks) is not int or ticks < 1:
            raise ValueError("expected positive tick count")
        if not callable(policy) and policy not in ("hold", "fixed_initial", "teacher"):
            raise ValueError("specify a study control or a policy function")
        donor, receiver, amp = self.geometry._starts(ids, 61200)
        data = [mujoco.MjData(self.model) for _ in range(len(donor))]
        initial = np.tile(self.model.jnt_range.mean(axis=1), (len(donor), 1))
        initial[:, :3] = donor
        initial[:, 6:9] = receiver
        for d, pose in zip(data, initial, strict=True):
            d.qpos[:] = pose
            d.ctrl[:] = pose
            mujoco.mj_forward(self.model, d)
        q, left0, right0 = self._sample(data)
        left, right = left0, right0
        initial_contacts = self._contacts(data)
        rows = {}
        low, high = self.model.actuator_ctrlrange[6:9].T
        for tick in range(ticks):
            error = (left - left0) - (right - right0)
            observed = q[:, 6:9]
            zeros = np.zeros_like(observed)
            obs = {
                "paired": np.column_stack([q[:, :3], observed, donor, receiver]),
                "structured": np.column_stack([observed, error, zeros, zeros]),
                "receiver": np.column_stack([observed, receiver, zeros, zeros]),
            }
            oracle = self._teacher(data, error)
            if callable(policy):
                request = np.asarray(policy(obs), dtype=float)
            elif policy == "teacher":
                request = oracle
            elif policy == "fixed_initial":
                request = receiver - observed
            else:
                request = zeros
            if request.shape != observed.shape or not np.isfinite(request).all():
                raise ValueError("expected three finite joint increments per receiving arm")
            goals = initial.copy()
            goals[:, :3] = donor + amp * math.sin(math.tau * (tick + 1) / 32)
            target = observed + request
            if not np.isfinite(target).all():
                raise ValueError("expected finite position target")
            goals[:, 6:9] = np.clip(target, low, high)
            for ep, (d, cmd) in enumerate(zip(data, goals, strict=True)):
                d.ctrl[:] = cmd
                mujoco.mj_step(self.model, d, nstep=10)
                mujoco.mj_forward(self.model, d)
                if np.any(d.warning.number) or not np.isfinite(d.qpos).all():
                    raise UnfinishedDynamics(
                        f"native warning or nonfinite result for {self.regime}, "
                        f"group {ids[ep // 2]}, twin {ep % 2}, tick {tick}: "
                        f"{d.warning.number.tolist()}"
                    )
            next_q, left, right = self._sample(data)
            frame = {
                "q_before": q,
                "q_after": next_q,
                "goal_rad": goals,
                "left_site_m": left,
                "right_site_m": right,
                "current_error_m": error,
                "next_error_m": (left - left0) - (right - right0),
                "time_after_s": np.array([d.time for d in data]),
                "contacts_after": self._contacts(data),
                "proposed": request,
                "labels": np.clip(observed + oracle, low, high) - observed,
                "clipped": target != goals[:, 6:9],
            }
            for key, value in frame.items():
                rows.setdefault(key, []).append(value.copy())
            q = next_q
        return {key: np.stack(value, axis=1) for key, value in rows.items()} | {
            "group": np.repeat(ids, 2),
            "direction": np.tile([-1, 1], len(ids)),
            "left_initial_m": left0,
            "right_initial_m": right0,
            "contacts_initial": initial_contacts,
        }


def actuator_score(trace):
    report = score(trace)
    before = trace["contacts_initial"][:, None, :]
    contacts = np.concatenate([before, trace["contacts_after"]], axis=1)
    tracking = np.abs(trace["q_after"] - trace["goal_rad"])
    return report | {
        "sampled_boundary_states": int(np.prod(contacts.shape[:2])),
        "model_contact_points_at_sampled_boundaries": int(contacts.sum()),
        "boundaries_with_contact": int(contacts.any(axis=2).sum()),
        "episodes_with_boundary_contact": int(contacts.any(axis=(1, 2)).sum()),
        "by_contact_class": dict(
            zip(CONTACT_CLASSES, contacts.sum(axis=(0, 1)).tolist(), strict=True)
        ),
        "donor_goal_mae_rad": tracking[:, :, :3].mean(axis=(0, 1)).tolist(),
        "receiving_goal_mae_rad": tracking[:, :, 6:9].mean(axis=(0, 1)).tolist(),
        "other_joint_max_abs_tracking_rad": tracking[:, :, [3, 4, 5, 9, 10, 11]]
        .max(axis=(0, 1))
        .tolist(),
        "last_simulation_time_s": trace["time_after_s"][:, -1].tolist(),
    }
