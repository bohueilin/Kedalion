"""SHADOW-mode divergence (appendix Table 8c SHADOW row): diagnostic only, never a gate.

A chunk predicted from the observation at tick t is compared with the human (teleop) action
actually sent at tick t + h, for h in the configured horizons; per action key the report gives
n, p50 and p99 of |predicted - human| (nearest-rank). A copycat policy passes any first-action
test, which is why several horizons are reported (Table 8c). shadow_record is the session's
shadow.json: the tap's tick log, chunks and human actions, the report, and the checkpoint digest.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from kedalion.bringup.timing import percentile
from kedalion.evidence.canonical import sha256_hex


def shadow_divergence(
    chunks: Sequence[tuple[int, Sequence[Mapping[str, float]]]],
    human: Sequence[Mapping[str, float]],
    horizons: Sequence[int],
) -> dict[int, dict[str, dict[str, float]]]:
    """chunks: (tick of the observation, predicted actions for ticks t, t+1, ...)."""
    report: dict[int, dict[str, dict[str, float]]] = {}
    for h in horizons:
        diffs: dict[str, list[float]] = {}
        for t, chunk in chunks:
            if h >= len(chunk) or t + h >= len(human):
                continue
            for key, value in chunk[h].items():
                diffs.setdefault(key, []).append(abs(value - human[t + h][key]))
        report[h] = {
            key: {"n": len(v), "p50": percentile(v, 50), "p99": percentile(v, 99)}
            for key, v in diffs.items()
        }
    return report


def checkpoint_sha256(pretrained_dir: Path) -> str:
    """SHA-256 of a checkpoint's weights file, model.safetensors (lerobot policies/pretrained.py:160
    with huggingface_hub's SAFETENSORS_SINGLE_FILE): the digest the ExperimentSpec, the launch
    plan and the promotion bundle bind."""
    return sha256_hex((Path(pretrained_dir) / "model.safetensors").read_bytes())


def shadow_record(
    tap: Any,
    horizons: Sequence[int],
    checkpoint: str,
    *,
    execution: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The SHADOW session record (shadow.json) of a ShadowTap after join()."""
    chunks = [(c["tick"], c["chunk"]) for c in tap.chunks]
    report = shadow_divergence(chunks, tap.human, horizons)
    record = {
        "schema_version": 1,
        "checkpoint_sha256": checkpoint,
        "horizons": list(horizons),
        "ticks": list(tap.ticks),
        "chunks": list(tap.chunks),
        "human": list(tap.human),
        "divergence": {str(h): v for h, v in report.items()},
    }
    if execution is not None:
        record["execution"] = dict(execution)
    return record
