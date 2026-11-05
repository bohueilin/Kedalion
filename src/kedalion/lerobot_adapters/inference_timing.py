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
import time
from pathlib import Path

from kedalion.bringup.config import Block1Config
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.storage import load_recording_config
from kedalion.bringup.timing import NS_PER_MS, summarize
from kedalion.bringup.trainlog import Table4cConfig


def main(argv=None) -> int:
    import torch
    from lerobot.datasets import LeRobotDataset
    from lerobot.policies.act import ACTPolicy
    from lerobot.policies.factory import make_pre_post_processors

    parser = argparse.ArgumentParser(prog="inference_timing")
    for flag in ("--policy-path", "--repo-id", "--dataset-root", "--evidence-dir", "--run-id"):
        parser.add_argument(flag, required=True)
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    root = Path(args.root)
    t4c = Table4cConfig.from_yaml(root / "configs/bringup/table4c.yaml")
    fps = load_recording_config(root / "configs/data/recording.yaml").fps
    factor = Block1Config.from_yaml(
        root / "configs/bringup/block1.yaml"
    ).chunk_inference.budget_factor
    device = torch.device("mps")
    policy = ACTPolicy.from_pretrained(args.policy_path).to(device)
    pre, _ = make_pre_post_processors(policy.config, pretrained_path=args.policy_path)
    dataset = LeRobotDataset(args.repo_id, root=args.dataset_root)
    durations = []
    for k in range(t4c.inference_warmup + t4c.inference_timed):
        item = dataset[k % len(dataset)]
        batch = {
            key: value.unsqueeze(0).to(device)
            for key, value in item.items()
            if key.startswith("observation.")
        }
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
    stats = summarize(durations)
    budget_ms = factor * policy.config.n_action_steps / fps * 1000.0
    evidence = Path(args.evidence_dir)
    seal_measurement(
        evidence,
        {
            "inference_timing.json": {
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
