"""Paired update and held-out comparisons for the generated constant-channel mean intervention."""

from __future__ import annotations

import math

import numpy as np

from kedalion.bringup.synthetic_act_heldout import METHODS, ORDER, _episodes
from kedalion.bringup.synthetic_train_cohort import CAMERAS
from kedalion.bringup.update_normalization import _expected, _scale
from kedalion.evidence.canonical import canonical_json_bytes

IMAGES = tuple("observation.images." + name for name in CAMERAS)


def _check(ok, msg):
    if not ok:
        raise ValueError(msg)


def paired_update(rows, originals, eps, native_stats, control_stats, reference, control):
    """Verify two completed updates whose raw rows independently joined the same original shard."""
    _check(
        canonical_json_bytes(reference.get("rows")) == canonical_json_bytes(control.get("rows")),
        "native processes received different original motion batches",
    )
    required = {"device": "cpu", "num_workers": 0, "num_processes": 1}
    _check(
        reference.get("runtime") == control.get("runtime") == required,
        "different update execution context",
    )
    witnesses = (reference, control)
    losses = [w.get("loss") for w in witnesses]
    _check(
        all(type(n) in (int, float) and math.isfinite(n) for n in losses),
        "invalid observed native loss",
    )
    tensors = [w["forward_tensors"] for w in witnesses]
    for key in (*IMAGES, "action_is_pad"):
        _check(
            key in tensors[0] and key in tensors[1] and tensors[0][key] == tensors[1][key],
            f"untreated image or padding tensor differs: {key}",
        )
    verified = []
    for stat, actual in zip((native_stats, control_stats), tensors, strict=True):
        expected = _expected(rows, originals, _scale(stat, eps))
        for key, (digest, shape) in expected.items():
            _check(
                actual.get(key) == {"sha256": digest, "shape": shape, "dtype": "torch.float32"},
                f"observed {key} differs from its original or treated normalization",
            )
        verified.append(expected)
    return {
        "native_loss": losses[0],
        "control_loss": losses[1],
        "loss_change": losses[1] - losses[0],
        "image_and_mask_matches": 4,
        "verified_motion_tensors": 4,
        "changed_motion": [k for k in verified[0] if verified[0][k] != verified[1][k]],
    }


def _horizon_summary(groups):
    n = sum(len(pre) for pre, _, _ in groups)
    fields = (
        "mean_abs_prediction_change",
        "mean_signed_prediction_change",
        "max_abs_prediction_change",
        "mae_change",
    )
    if not n:
        return dict.fromkeys(fields) | {"n": 0}
    native, control, targets = (
        np.concatenate(arrays, axis=0) for arrays in zip(*groups, strict=True)
    )
    delta = control - native
    values = [
        np.abs(delta).mean(0),
        delta.mean(0),
        np.abs(delta).max(0),
        np.abs(control - targets).mean(0) - np.abs(native - targets).mean(0),
    ]
    return {"n": n} | {
        name: dict(zip(ORDER, vec.tolist(), strict=True))
        for name, vec in zip(fields, values, strict=True)
    }


def paired_forecasts(rows, reference, control):
    """Compare inverse-normalized native outputs in each motor's original coordinate."""
    episodes, _ = _episodes(rows)
    target = np.asarray([r["action"] for r in rows], dtype=np.float64)
    _check(reference.keys() == control.keys() == set(METHODS), "missing paired forecast condition")
    size = None
    reports = {}
    for name in METHODS:
        a, b = (np.asarray(source[name], dtype=np.float64) for source in (reference, control))
        _check(
            a.ndim == 3
            and a.shape == b.shape
            and a.shape[0] == len(rows)
            and a.shape[1] > 0
            and a.shape[2] == 12
            and np.isfinite(a).all()
            and np.isfinite(b).all()
            and (size is None or a.shape == size),
            "invalid, incomplete or differently shaped paired prediction arrays",
        )
        size = a.shape
        pooled = [[] for _ in range(a.shape[1])]
        by_episode = {}
        for ep, ids in episodes.items():
            metrics = []
            for h, groups in enumerate(pooled):
                count = len(ids) - h
                triple = []
                if count > 0:
                    triple = [(a[ids[:count], h], b[ids[:count], h], target[ids[h:]])]
                    groups.extend(triple)
                metrics.append(_horizon_summary(triple))
            by_episode[str(ep)] = metrics
        reports[name] = {
            "pooled": [_horizon_summary(v) for v in pooled],
            "by_source_episode": by_episode,
        }
    return reports
