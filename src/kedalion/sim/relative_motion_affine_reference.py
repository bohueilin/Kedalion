"""Independent training fit and per-tick single-arm replay for the affine comparison."""

import math

import numpy as np

from kedalion.sim.relative_motion_reference import SingleArmReference, _close


def refit(rows, groups, stored, diagnostics):
    # Rebuild membership from the declared group IDs independently of the saved mask.
    membership = np.isin(rows["group"], groups)
    labels = rows["labels"][membership].reshape(-1, 3)
    held = rows["labels"][~membership]
    coefs = {}
    for name in ("receiver", "paired", "structured"):
        values = rows[name][membership].reshape(-1, 12)
        x = np.column_stack((np.ones(len(values)), values))
        u, s, vt = np.linalg.svd(x, full_matrices=False)
        use = s > s.max() * max(x.shape) * np.finfo(float).eps
        coef = vt[use].T @ ((u[:, use].T @ labels) / s[use, None])
        _close(stored[name], coef, f"{name} coefficient fit")
        features = rows[name][~membership]
        predictions = np.concatenate((np.ones_like(features[:, :, :1]), features), axis=2) @ coef
        mae = np.abs(predictions - held).mean(axis=(0, 1))
        _close(np.array(diagnostics[name]["axis_increment_mae_rad"]), mae, f"{name} withheld MAE")
        if diagnostics[name]["rank"] != int(use.sum()):
            raise ValueError(f"independent fit rank differs for {name}")
        coefs[name] = coef
    return coefs


class AffineReplay(SingleArmReference):
    def check_affine(self, trace, groups, policy, response, coefs):
        """Verify twin order, observations, raw prediction and the resulting next physical state."""
        if not np.array_equal(trace["group"], np.repeat(groups, 2)) or not np.array_equal(
            trace["direction"], np.tile([-1, 1], len(groups))
        ):
            raise ValueError("independent affine replay disagrees on ordered twin identities")
        low, high = self.model.jnt_range[:3].T
        mid, span = (high + low) / 2, high - low
        norms = []
        for episode, (group, sign) in enumerate(
            zip(trace["group"], trace["direction"], strict=True)
        ):
            rng = np.random.Generator(np.random.PCG64(61200 + int(group)))
            d0, q = (rng.uniform(mid - span / 8, mid + span / 8) for _ in range(2))
            q0 = q.copy()
            amp = sign * rng.uniform(-1.0, 1.0, 3) * span / 32
            anchor = self._site(d0) - self._site(q0)
            errors = []
            for tick in range(32):
                wave = math.sin(math.tau * tick / 32)
                donor = d0 + amp * wave
                xyz, jac = self._site(q, jacobian=True)
                error = (self._site(donor) - xyz) - anchor
                paired = np.r_[donor, q, d0, q0]
                features = {
                    "paired": paired,
                    "structured": np.r_[q, error, np.zeros(6)],
                    "receiver": np.r_[q, q0, np.zeros(6)],
                }
                u, s, vt = np.linalg.svd(jac)
                teacher = (
                    vt.T @ ((s / (s**2 + (s[0] / 10) ** 2)) * (u.T @ error))
                    if s[0] > 0
                    else np.zeros(3)
                )
                if policy == "reversed_teacher":
                    proposal = -teacher
                elif policy == "swapped_donor":
                    other = paired.copy()
                    other[:3] = d0 - amp * wave
                    proposal = np.r_[1, other] @ coefs["paired"]
                else:
                    proposal = np.r_[1, features[policy]] @ coefs[policy]
                witnessed = trace["proposed"][episode, tick]
                # The original independent source replay tolerates binary64 solver roundoff.
                if not np.allclose(witnessed, proposal, rtol=1e-12, atol=3e-10):
                    raise ValueError(f"independent replay disagrees on {policy} prediction")
                target = q + witnessed
                bounded = np.clip(target, low, high)
                next_q = q + response * (bounded - q)
                next_d = d0 + amp * math.sin(math.tau * (tick + 1) / 32)
                next_error = self._site(next_d) - self._site(next_q) - anchor
                row = features | {
                    "current_error_m": error,
                    "next_error_m": next_error,
                    "labels": np.clip(q + teacher, low, high) - q,
                    "applied": bounded - q,
                    "right_after": next_q,
                    "clipped": bounded != target,
                }
                for field, value in row.items():
                    _close(trace[field][episode, tick], value, field)
                errors.append(np.linalg.norm(next_error) * 1000)
                q = next_q
            norms.append(errors)
        return np.array(norms)
