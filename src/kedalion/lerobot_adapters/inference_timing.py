"""Appendix Table 4c item 5: ACT chunk inference timing on MPS with a real checkpoint.

`uv run python -m kedalion.lerobot_adapters.inference_timing --policy-path P --repo-id R
 --dataset-root D --evidence-dir E --run-id ID`
Batches are dataset items prepared as lerobot_train.py:596-608 prepares them (uint8 camera
frames to float, then the policy preprocessor); torch.mps.synchronize() brackets every call.
Condition recorded with the result: dataset frames, cameras and encoder idle (the SHADOW run
logs inference wall time with cameras streaming).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from kedalion.bringup.config import Block1Config
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.shadow import checkpoint_sha256
from kedalion.bringup.storage import load_recording_config
from kedalion.bringup.timing import ACT_FORWARD_SCOPE, NS_PER_MS, summarize
from kedalion.bringup.trainlog import Table4cConfig
from kedalion.lerobot_adapters.act_checkpoint import load_act_checkpoint


def main(argv=None) -> int:
    import torch
    from lerobot.datasets import LeRobotDataset
    from lerobot.policies.factory import make_pre_post_processors

    parser = argparse.ArgumentParser(prog="inference_timing")
    for flag in ("--policy-path", "--repo-id", "--dataset-root", "--evidence-dir", "--run-id"):
        parser.add_argument(flag, required=True)
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    root = Path(args.root)
    t4c = Table4cConfig.from_yaml(root / "configs/bringup/table4c.yaml")
    # Appendix Table 7d: 1,000 measured calls after 100 warm-ups, or more.
    if t4c.inference_warmup < 100 or t4c.inference_timed < 1000:
        print(
            "REFUSED: Table 7d requires 100 warm-ups and at least 1,000 timed calls",
            file=sys.stderr,
        )
        return 2
    fps = load_recording_config(root / "configs/data/recording.yaml").fps
    factor = Block1Config.from_yaml(
        root / "configs/bringup/block1.yaml"
    ).chunk_inference.budget_factor
    device = torch.device("mps")
    weights = Path(args.policy_path)
    digest = checkpoint_sha256(weights)
    policy = load_act_checkpoint(weights, str(device)).to(device=device, dtype=torch.float32).eval()
    if checkpoint_sha256(weights) != digest:
        print("REFUSED: checkpoint weights changed during policy load", file=sys.stderr)
        return 2
    pre, _ = make_pre_post_processors(policy.config, pretrained_path=args.policy_path)
    dataset = LeRobotDataset(args.repo_id, root=args.dataset_root)
    durations = []
    warmups = 0
    observation_keys = set()
    for k in range(t4c.inference_warmup + t4c.inference_timed):
        item = dataset[k % len(dataset)]
        batch = {
            key: value.unsqueeze(0).to(device)
            for key, value in item.items()
            if key.startswith("observation.")
        }
        observation_keys.update(batch)
        for cam in dataset.meta.camera_keys:
            if batch[cam].dtype == torch.uint8:
                batch[cam] = batch[cam].to(dtype=torch.float32) / 255.0
        with torch.inference_mode():
            processed = pre(batch)
            torch.mps.synchronize()
            start = time.perf_counter_ns()
            policy.predict_action_chunk(processed)
            torch.mps.synchronize()
            elapsed = time.perf_counter_ns() - start
        if k >= t4c.inference_warmup:
            durations.append(elapsed / NS_PER_MS)
        else:
            warmups += 1
    stats = summarize(durations)
    budget_ms = factor * policy.config.n_action_steps / fps * 1000.0
    evidence = Path(args.evidence_dir)
    seal_measurement(
        evidence,
        {
            "inference_timing.json": {
                "schema_id": "kedalion.act-forward-timing.v2",
                "percentile_method": "exact-decimal-nearest-rank",
                "checkpoint_sha256": digest,
                "scope": ACT_FORWARD_SCOPE,
                "warmup_calls": warmups,
                "forward_ms": durations,
                "camera_keys": sorted(dataset.meta.camera_keys),
                "observation_keys": sorted(observation_keys),
                "condition": "dataset frames; cameras and encoder idle; fp32; batch 1",
                "torch": torch.__version__,
                "n_action_steps": policy.config.n_action_steps,
                "fps": fps,
                "ms": stats.__dict__,
                "budget_ms": budget_ms,
            }
        },
    )
    record, path = record_measurement(
        root,
        evidence,
        criterion="block1-05-act-chunk-inference",
        threshold=budget_ms,
        unit="ms",
        comparator="<=",
        run_id=args.run_id,
        measured_value=stats.p99,
        label="computed appendix Table 5 (chunk turnaround <= 0.5 x n_action_steps / fps)",
    )
    print(stats)
    print(f"{record.outcome} {path.relative_to(root).as_posix()}")
    return 0 if record.outcome == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
