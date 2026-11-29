"""Whole-arm model witnesses for a rigid relative placement of two frozen jaw assemblies."""

import math

import mujoco
import numpy as np

from kedalion.sim.model import MOTORS

POSE_TOL_M = math.sqrt(np.finfo(float).eps)


def _rotation(value):
    r = np.asarray(value, dtype=float)
    eps = 64 * np.finfo(float).eps
    if (
        r.shape != (3, 3)
        or not np.allclose(r.T @ r, np.eye(3), atol=eps, rtol=0)
        or abs(np.linalg.det(r) - 1) > eps
    ):
        raise ValueError("expected a proper three-dimensional rotation")
    return r


def gauge_transform(donor_position, donor_rotation, center, relative_world_rotation):
    """Express rotation about the original virtual gauge centre in the fixed donor body frame."""
    p = np.asarray(donor_position, dtype=float)
    c = np.asarray(center, dtype=float)
    if p.shape != (3,) or c.shape != (3,) or not np.isfinite((p, c)).all():
        raise ValueError("expected two finite world positions")
    donor = _rotation(donor_rotation)
    r = _rotation(relative_world_rotation)
    return donor.T @ (c + r @ (p - c) - p), donor.T @ r @ donor


def gap_classes(values, hold_m):
    gaps = np.asarray(values, dtype=float)
    if (
        gaps.ndim != 1
        or not len(gaps)
        or not np.isfinite(gaps).all()
        or not np.isfinite(hold_m)
        or hold_m <= 0
    ):
        raise ValueError("expected finite signed distances and a positive jaw guard")
    return {"strictly_disjoint": (gaps > 0).tolist(), "below_jaw_hold": (gaps < hold_m).tolist()}


def phased_path(start, terminal, subdivisions):
    """Sample donor presentation, receiving approach, donor withdrawal and receiver return."""
    a = np.asarray(start, dtype=float)
    b = np.asarray(terminal, dtype=float)
    if (
        a.shape != (12,)
        or b.shape != (12,)
        or not np.isfinite((a, b)).all()
        or type(subdivisions) is not int
        or subdivisions < 1
    ):
        raise ValueError("expected two finite model configurations and positive subdivisions")
    corners = np.stack([a, np.r_[b[:6], a[6:]], b, np.r_[a[:6], b[6:]], a])
    segments = [
        np.linspace(x, y, subdivisions + 1)[1:]
        for x, y in zip(corners[:-1], corners[1:], strict=True)
    ]
    return np.vstack([a, *segments]), np.r_[0, np.repeat(np.arange(1, 5), subdivisions)]


class WholeArmFit:
    """Fit a tetrahedral frame of four body-fixed points for a full relative pose."""

    def __init__(self, model, jaw_angle, marker_arm_m, mode):
        if (
            mode not in {"anchored", "cooperative"}
            or not np.isfinite(marker_arm_m)
            or marker_arm_m <= 0
        ):
            raise ValueError("expected a placement mode and positive frame-arm length")
        self.model = model
        self.data = mujoco.MjData(model)
        self.mode = mode
        self.markers = np.vstack((np.zeros(3), np.eye(3) * marker_arm_m))
        self.zero = np.zeros(model.nq)
        sides = ("left_", "right_")
        self.bodies = [model.body(s + "gripper").id for s in sides]
        joints = [
            model.joint(s + k)
            for s in sides
            for k in MOTORS[:-1]
            if mode == "cooperative" or s == "right_"
        ]
        self.address = np.array([j.qposadr[0] for j in joints], dtype=int)
        self.columns = np.array([j.dofadr[0] for j in joints], dtype=int)
        self.bounds = np.stack([j.range for j in joints])
        for side in sides:
            jaw = model.joint(side + "gripper")
            if not jaw.range[0] <= jaw_angle <= jaw.range[1]:
                raise ValueError("fixed jaw angle outside model geometry")
            self.zero[jaw.qposadr] = jaw_angle
        self._jp = np.empty((3, model.nv))
        self._jr = np.empty((3, model.nv))

    def _pose(self, q):
        x = np.asarray(q, dtype=float)
        if x.shape != self.address.shape or not np.isfinite(x).all():
            raise ValueError("expected one finite value per adjustable joint")
        self.data.qpos[:] = self.zero
        self.data.qpos[self.address] = x
        mujoco.mj_kinematics(self.model, self.data)
        mujoco.mj_comPos(self.model, self.data)

    def realized(self, q):
        self._pose(q)
        p, r = self.data.xpos[self.bodies], self.data.xmat[self.bodies].reshape(2, 3, 3)
        return r[0].T @ (p[1] - p[0]), r[0].T @ r[1]

    def _points(self, side, local):
        b = self.bodies[side]
        d = self.data
        offsets = local @ d.xmat[b].reshape(3, 3).T
        mujoco.mj_jacBody(self.model, d, self._jp, self._jr, b)
        jr = self._jr[:, self.columns].T
        jac = self._jp[:, self.columns][None, :, :] + np.cross(
            jr[None, :, :], offsets[:, None, :]
        ).transpose(0, 2, 1)
        return d.xpos[b] + offsets, jac

    def evaluate(self, q, target):
        self._pose(q)
        off, rot = target
        wanted, j_l = self._points(0, off + self.markers @ rot.T)
        current, j_r = self._points(1, self.markers)
        orientation = self.data.xmat[self.bodies].reshape(2, 3, 3)
        rot_error = (orientation[0] @ rot).T @ orientation[1]
        sine = (rot_error - rot_error.T)[(2, 0, 1), (1, 2, 0)] / 2
        angle = math.atan2(float(np.linalg.norm(sine)), (np.trace(rot_error) - 1) / 2)
        residual = current - wanted
        return (
            residual.ravel(),
            (j_r - j_l).reshape(12, -1),
            float(np.linalg.norm(residual[0])),
            angle,
        )

    def starts(self, seed=1904):
        lo, hi = self.bounds.T
        return np.vstack(
            (
                np.zeros(len(lo)),
                (lo + hi) / 2,
                np.random.default_rng(seed).uniform(lo, hi, (6, len(lo))),
            )
        )

    def _candidate(self, start, target):
        lo, hi = self.bounds.T
        q = np.array(start, dtype=float, copy=True)
        if not ((q >= lo) & (q <= hi)).all():
            raise ValueError("IK start outside joint ranges")
        reason = "iteration_limit"
        iteration = 0
        for _ in range(120):
            iteration += 1
            e, j, _, _ = self.evaluate(q, target)
            if np.linalg.norm(e.reshape(4, 3), axis=1).max() <= POSE_TOL_M:
                reason = "numerical_pose_witness"
                break
            active = np.ones(len(q), dtype=bool)
            for _ in range(len(q)):
                a = j[:, active]
                scale = max(np.linalg.norm(a, ord="fro"), np.finfo(float).eps)
                step = np.zeros_like(q)
                step[active] = np.linalg.solve(
                    a.T @ a + np.eye(a.shape[1]) * (0.001 * scale) ** 2, -a.T @ e
                )
                outward = ((q <= lo) & (step < 0)) | ((q >= hi) & (step > 0))
                if not outward.any():
                    break
                active &= ~outward
                if not active.any():
                    step.fill(0)
                    break
            step /= max(1.0, float(np.abs(step).max()) / 0.35)
            accepted = False
            for power in range(14):
                proposal = np.clip(q + step * 2.0 ** (-power), lo, hi)
                trial = self.evaluate(proposal, target)[0]
                if trial @ trial < e @ e:
                    q = proposal
                    accepted = True
                    break
            if not accepted:
                reason = "stationary_or_box_boundary"
                break
        e, _, p, angle = self.evaluate(q, target)
        maxerr = float(np.linalg.norm(e.reshape(4, 3), axis=1).max())
        full = self.data.qpos.copy()
        return {
            "model_qpos_rad": full.tolist(),
            "max_marker_residual_m": maxerr,
            "residual_l2_m": float(np.linalg.norm(e)),
            "origin_residual_m": p,
            "orientation_residual_rad": angle,
            "iterations": iteration,
            "stop": reason,
            "numerical_pose_witness": maxerr <= POSE_TOL_M,
        }

    def solve(self, target, starts=None):
        p, r = target
        p = np.asarray(p, dtype=float)
        r = _rotation(r)
        starts = self.starts() if starts is None else np.asarray(starts, dtype=float)
        if (
            p.shape != (3,)
            or not np.isfinite(p).all()
            or starts.ndim != 2
            or starts.shape[1] != len(self.address)
            or not len(starts)
        ):
            raise ValueError("expected a relative target and complete initial configurations")
        results = [self._candidate(start, (p, r)) for start in starts]
        best = min(
            range(len(results)),
            key=lambda i: (results[i]["max_marker_residual_m"], results[i]["residual_l2_m"], i),
        )
        return {"best_index": best, "candidates": results}
