"""Generated free-space imitation task in the two SO-101 model frames."""

from __future__ import annotations

import math

import mujoco
import numpy as np

from kedalion.sim.bimanual_alignment import _groups, _joints
from kedalion.sim.model import bimanual_model


def teacher_increment(jacobian, error_m):
    """Damped differential IK at the current receiving pose, in model radians."""
    _, singular, _ = np.linalg.svd(jacobian, full_matrices=False)
    if singular[0] == 0:
        return np.zeros(3)
    damping = 0.1 * singular[0]  # Synthetic relative-motion study design.
    system = jacobian @ jacobian.T + np.eye(3) * damping**2
    return jacobian.T @ np.linalg.solve(system, error_m)


class RelativeMotionPlant:
    """Three proximal DOF per arm in model radians. Each instance owns its scratch state."""

    def __init__(self, model):
        self.model = model
        self.data = mujoco.MjData(model)
        self._donor, left = _joints(model, "left_")
        self._receiver, right = _joints(model, "right_")
        self.donor_ranges = left[:3]
        self.receiver_ranges = right[:3]
        self.data.qpos[self._donor] = left.mean(axis=1)
        self.data.qpos[self._receiver] = right.mean(axis=1)
        self._columns = [
            int(model.jnt_dofadr[int(model.joint("right_" + n).id)])
            for n in ("shoulder_pan", "shoulder_lift", "elbow_flex")
        ]
        self._left_site = model.site("left_gripperframe").id
        self._right_site = model.site("right_gripperframe").id
        self._jac = np.empty((3, model.nv))

    @classmethod
    def from_xml(cls, xml_path, right_translation=(0.0, -0.4, 0.0)):
        """Build the declared synthetic base placement at zero yaw."""
        return cls(bimanual_model(xml_path, right_translation))

    def geometry(self, donor, receiver):
        self.data.qpos[self._donor[:3]] = donor
        self.data.qpos[self._receiver[:3]] = receiver
        mujoco.mj_kinematics(self.model, self.data)
        mujoco.mj_comPos(self.model, self.data)
        mujoco.mj_jacSite(self.model, self.data, self._jac, None, self._right_site)
        return (
            self.data.site_xpos[self._left_site].copy(),
            self.data.site_xpos[self._right_site].copy(),
            self._jac[:, self._columns].copy(),
        )

    def _starts(self, ids, seed_base):
        donor, receiver, amplitude = [], [], []
        for group in ids:
            rng = np.random.default_rng(seed_base + group)
            for rows, limits in ((donor, self.donor_ranges), (receiver, self.receiver_ranges)):
                mid, width = limits.mean(axis=1), np.ptp(limits, axis=1) / 8
                start = rng.uniform(mid - width, mid + width)
                rows.extend([start, start])
            amp = rng.uniform(-1, 1, size=3) * np.ptp(self.donor_ranges, axis=1) / 32
            amplitude.extend([-amp, amp])
        return tuple(np.stack(x) for x in (donor, receiver, amplitude))

    def _measure(self, donor, receiver):
        return tuple(
            np.stack(values)
            for values in zip(
                *(self.geometry(left, right) for left, right in zip(donor, receiver, strict=True)),
                strict=True,
            )
        )

    def rollout(
        self, group_ids, policy, *, response=1.0, ticks=32, seed_base=61200, donor_profile=None
    ):
        """Advance matched twin trajectories with causal policy inputs; keep every next-tick error.

        The callback receives independent copies of paired, structured and receiver feature
        matrices. The teacher and hold controls can also be selected by name. Synthetic lag
        acts on the clipped joint target. The donor's normalized profile starts at zero and stays
        within its sampled amplitude.
        """
        ids = _groups(group_ids)
        if (
            type(ticks) is not int
            or ticks <= 0
            or not np.isfinite(response)
            or not 0 < response <= 1
        ):
            raise ValueError("expected positive tick count and response in (0, 1]")
        if not callable(policy) and policy not in ("teacher", "hold"):
            raise ValueError("choose a generated teacher, hold control or policy callback")
        if donor_profile is None:
            profile = [math.sin(math.tau * t / 32) for t in range(ticks + 1)]
        else:
            profile = np.array(donor_profile, dtype=float, copy=True)
            if (
                profile.shape != (ticks + 1,)
                or not np.isfinite(profile).all()
                or profile[0] != 0
                or np.any(np.abs(profile) > 1)
            ):
                raise ValueError(
                    "expected a finite donor profile from zero in [-1, 1] for every tick"
                )
        donor0, receiver0, amplitude = self._starts(ids, seed_base)
        donor, receiver = donor0.copy(), receiver0.copy()
        left0, right0, jac = self._measure(donor, receiver)
        left, right = left0, right0
        rows = {}
        for tick in range(ticks):
            error = (left - left0) - (right - right0)
            zeros = np.zeros_like(receiver)
            inputs = {
                "paired": np.column_stack([donor, receiver, donor0, receiver0]),
                "structured": np.column_stack([receiver, error, zeros, zeros]),
                "receiver": np.column_stack([receiver, receiver0, zeros, zeros]),
            }
            teacher = np.stack([teacher_increment(j, e) for j, e in zip(jac, error, strict=True)])
            low, high = self.receiver_ranges.T
            labels = np.clip(receiver + teacher, low, high) - receiver
            if callable(policy):
                proposed = np.asarray(policy({k: v.copy() for k, v in inputs.items()}), dtype=float)
            else:
                proposed = teacher if policy == "teacher" else zeros
            if proposed.shape != receiver.shape or not np.isfinite(proposed).all():
                raise ValueError("policy must return three finite joint increments per episode")
            target = receiver + proposed
            if not np.isfinite(target).all():
                raise ValueError("policy target must be finite")
            clipped = np.clip(target, low, high)
            applied = clipped - receiver
            receiver = receiver + response * applied
            donor = donor0 + amplitude * profile[tick + 1]
            left, right, jac = self._measure(donor, receiver)
            frame = inputs | {
                "current_error_m": error,
                "next_error_m": (left - left0) - (right - right0),
                "labels": labels,
                "proposed": proposed,
                "applied": applied,
                "right_after": receiver,
                "clipped": target != clipped,
            }
            for key, value in frame.items():
                rows.setdefault(key, []).append(value.copy())
        return {key: np.stack(values, axis=1) for key, values in rows.items()} | {
            "group": np.repeat(ids, 2),
            "direction": np.tile([-1, 1], len(ids)),
        }


def score(trace):
    groups = np.asarray(trace["group"])
    directions = np.asarray(trace["direction"])
    if (
        groups.ndim != 1
        or not len(groups)
        or len(groups) % 2
        or not np.array_equal(groups[::2], groups[1::2])
        or len(set(groups[::2])) != len(groups) // 2
        or not np.array_equal(directions, np.tile([-1, 1], len(groups) // 2))
    ):
        raise ValueError("expected one complete ordered twin pair per group")
    errors = np.asarray(trace["next_error_m"]) * 1000
    if (
        errors.ndim != 3
        or errors.shape[::2] != (len(groups), 3)
        or not errors.shape[1]
        or not np.isfinite(errors).all()
    ):
        raise ValueError("expected finite next-step XYZ per episode and tick")
    norms = np.linalg.norm(errors, axis=2)
    return {
        "groups": len(groups) // 2,
        "episodes": len(groups),
        "steps": int(norms.size),
        "next_mean_mm": float(norms.mean()),
        "next_rms_mm": float(np.sqrt(np.mean(norms**2))),
        "axis_mae_mm": np.mean(np.abs(errors), axis=(0, 1)).tolist(),
        "final_mean_mm": float(norms[:, -1].mean()),
        "clipped_steps": int(np.any(trace["clipped"], axis=-1).sum()),
        "increment_mae_rad": np.mean(
            np.abs(trace["proposed"] - trace["labels"]), axis=(0, 1)
        ).tolist(),
        "per_group_next_mean_mm": [
            {"group": int(group), "mm": float(rows.mean())}
            for group, rows in zip(groups[::2], norms.reshape(-1, 2, norms.shape[1]), strict=True)
        ],
    }
