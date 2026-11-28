"""Independent single-arm reconstruction of the generated teacher and hold controls."""

import math

import mujoco
import numpy as np


def _close(observed, expected, field):
    # Same binary64 reproducibility tolerances as the original independent source study.
    if observed.shape != expected.shape or not np.allclose(
        observed, expected, rtol=1e-12, atol=2e-12
    ):
        raise ValueError(f"independent replay disagrees on {field}")


class SingleArmReference:
    """Reconstruct the two identical model geometries using one pinned, unprefixed arm."""

    def __init__(self, model):
        self.model = model
        self.data = mujoco.MjData(model)
        self.data.qpos[:] = model.jnt_range.mean(axis=1)
        self.site = model.site("gripperframe").id
        self.jacobian = np.empty((3, model.nv))

    def _site(self, q, jacobian=False):
        self.data.qpos[:3] = q
        mujoco.mj_kinematics(self.model, self.data)
        position = self.data.site_xpos[self.site].copy()
        if not jacobian:
            return position
        mujoco.mj_comPos(self.model, self.data)
        mujoco.mj_jacSite(self.model, self.data, self.jacobian, None, self.site)
        return position, self.jacobian[:, :3].copy()

    def check(self, trace, groups, policy, response):
        """Replay source order, policy labels, feedback, motion and the task-space outcome."""
        if not np.array_equal(trace["group"], np.repeat(groups, 2)) or not np.array_equal(
            trace["direction"], np.tile([-1, 1], len(groups))
        ):
            raise ValueError("independent replay disagrees on ordered twin identities")
        low, high = self.model.jnt_range[:3].T
        mid, span = (high + low) / 2, high - low
        for i, (g, sign) in enumerate(zip(trace["group"], trace["direction"], strict=True)):
            rng = np.random.Generator(np.random.PCG64(61200 + int(g)))
            donor0, receiver0 = (rng.uniform(mid - span / 8, mid + span / 8) for _ in range(2))
            amplitude = sign * rng.uniform(-1.0, 1.0, 3) * span / 32
            anchor = self._site(donor0) - self._site(receiver0)
            receiver = receiver0.copy()
            expected = {}
            for tick in range(32):
                donor = donor0 + amplitude * math.sin(math.tau * tick / 32)
                position, j = self._site(receiver, jacobian=True)
                error = (self._site(donor) - position) - anchor
                # The offset of the stationary right base cancels in the change from anchor.
                u, s, vt = np.linalg.svd(j)
                correction = (
                    vt.T @ ((s / (s**2 + (s[0] / 10) ** 2)) * (u.T @ error))
                    if s[0] > 0
                    else np.zeros(3)
                )
                label = np.clip(receiver + correction, low, high) - receiver
                proposed = correction if policy == "teacher" else np.zeros(3)
                target = receiver + proposed
                bounded = np.clip(target, low, high)
                applied = bounded - receiver
                # Use each witnessed raw increment as the next anchor, after independently
                # checking the proposal. This prevents solver roundoff feeding back for 32 ticks.
                witnessed = trace["proposed"][i, tick]
                next_receiver = receiver + response * (
                    np.clip(receiver + witnessed, low, high) - receiver
                )
                next_donor = donor0 + amplitude * math.sin(math.tau * (tick + 1) / 32)
                row = {
                    "paired": np.r_[donor, receiver, donor0, receiver0],
                    "receiver": np.r_[receiver, receiver0, np.zeros(6)],
                    "structured": np.r_[receiver, error, np.zeros(6)],
                    "current_error_m": error,
                    "next_error_m": self._site(next_donor) - self._site(next_receiver) - anchor,
                    "labels": label,
                    "proposed": proposed,
                    "applied": applied,
                    "right_after": next_receiver,
                    "clipped": bounded != target,
                }
                for field, value in row.items():
                    expected.setdefault(field, []).append(value)
                receiver = next_receiver
            for field, values in expected.items():
                _close(trace[field][i], np.stack(values), field)
        return 64 * len(groups)
