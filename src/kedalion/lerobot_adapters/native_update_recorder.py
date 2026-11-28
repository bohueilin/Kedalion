"""Opt-in update witness for an isolated LeRobot CPU trainer on generated data."""

from __future__ import annotations

import hashlib
import os
from contextlib import ExitStack
from functools import wraps
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from kedalion.evidence.canonical import canonical_json_line

_IDS = ("episode_index", "frame_index", "index")


def _native():
    import torch
    from accelerate.optimizer import AcceleratedOptimizer
    from lerobot.policies.act.modeling_act import ACTPolicy
    from lerobot.processor.pipeline import DataProcessorPipeline
    from lerobot.scripts import lerobot_train

    return SimpleNamespace(
        trainer=lerobot_train,
        pipeline=DataProcessorPipeline,
        policy=ACTPolicy,
        accelerated=AcceleratedOptimizer,
        adam=torch.optim.AdamW,
        is_tensor=torch.is_tensor,
    )


def _tensor_pins(batch, is_tensor):
    return {
        key: {
            "dtype": str(value.dtype),
            "shape": list(value.shape),
            "sha256": hashlib.sha256(
                value.detach().contiguous().cpu().numpy().tobytes()
            ).hexdigest(),
        }
        for key, value in batch.items()
        if is_tensor(value)
    }


def _source_rows(batch):
    values = {
        key: batch[key].tolist() for key in (*_IDS, "action", "action_is_pad", "observation.state")
    }
    return [
        dict(zip(_IDS, (episode, frame, index), strict=True))
        | {"raw_observation_state": state, "raw_target_sequence": action, "action_is_pad": pad}
        for episode, frame, index, action, pad, state in zip(*values.values(), strict=True)
    ]


class _UpdateObserver:
    def __init__(self, deps, context, output):
        self.deps = deps
        self.context = context
        self.output = output
        self.last_step = context["start_step"]
        self.witness = None
        self.batch = self.policy = self.optimizer = None
        self.workers = None

    def write(self, row):
        self.output.write(canonical_json_line(row))
        self.output.flush()
        os.fsync(self.output.fileno())

    def flush_update(self):
        if self.witness is not None:
            self.write({"kind": "update", "step": self.last_step + 1, "witness": self.witness})
            self.witness = self.batch = self.policy = self.optimizer = None

    def loader(self, original):
        @wraps(original)
        def cycle(loader):
            if loader.num_workers != 0:
                raise ValueError("the native witness requires zero workers")
            self.workers = loader.num_workers
            return original(loader)

        return cycle

    def preprocess(self, original):
        @wraps(original)
        def process(pipeline, batch, *args, **kwargs):
            if not isinstance(batch, dict) or not all(key in batch for key in _IDS):
                return original(pipeline, batch, *args, **kwargs)
            if self.witness is not None:
                raise ValueError("two preprocessed batches compete for the same update")
            rows = _source_rows(batch)
            result = original(pipeline, batch, *args, **kwargs)
            self.batch = result
            self.witness = {
                "rows": rows,
                "processed_tensors": _tensor_pins(result, self.deps.is_tensor),
                "events": ["preprocessor_returned"],
            }
            return result

        return process

    def update(self, original):
        @wraps(original)
        def update(
            train_metrics, policy, batch, optimizer, grad_clip_norm, accelerator, *args, **kwargs
        ):
            if self.witness is None or self.batch is not batch:
                raise ValueError("update did not receive the witnessed preprocessor batch")
            if train_metrics.steps != self.last_step or self.last_step >= self.context["end_step"]:
                raise ValueError("native step differs from expected journal position")
            if (
                self.workers != 0
                or accelerator.num_processes != 1
                or accelerator.device.type != "cpu"
            ):
                raise ValueError(
                    "native observer requires a single-process CPU trainer and zero workers"
                )
            self.witness["runtime"] = {
                "num_workers": self.workers,
                "num_processes": accelerator.num_processes,
                "device": accelerator.device.type,
            }
            self.policy, self.optimizer = policy, optimizer
            self.witness["events"].append("update_enter")
            result = original(
                train_metrics,
                policy,
                batch,
                optimizer,
                grad_clip_norm,
                accelerator,
                *args,
                **kwargs,
            )
            self.witness["events"].append("update_return")
            self.flush_update()
            self.last_step += 1
            return result

        return update

    def forward(self, original):
        @wraps(original)
        def forward(policy, batch, *args, **kwargs):
            if policy is not self.policy or batch is not self.batch or self.witness is None:
                raise ValueError("ACT forward did not receive the witnessed update and batch")
            pins = _tensor_pins(batch, self.deps.is_tensor)
            if pins != self.witness["processed_tensors"]:
                raise ValueError("preprocessed batch bytes changed before forward")
            self.witness.update(
                forward_tensors=pins,
                identity_fields_at_forward={
                    key: batch[key].tolist() if key in batch else None for key in _IDS
                },
                same_preprocessed_object_at_forward=True,
            )
            self.witness["events"].append("forward_enter")
            result = original(policy, batch, *args, **kwargs)
            self.witness["events"].append("forward_return")
            self.witness["loss"] = float(result[0].item())
            return result

        return forward

    def step(self, original, name):
        @wraps(original)
        def step(optimizer, *args, **kwargs):
            if self.optimizer is None or self.witness is None:
                raise ValueError("optimizer called outside a witnessed update")
            expected = self.optimizer if name == "accelerated" else self.optimizer.optimizer
            if optimizer is not expected:
                raise ValueError("optimizer differs from the witnessed update")
            self.witness["events"].append(name + "_step_enter")
            result = original(optimizer, *args, **kwargs)
            self.witness["events"].append(name + "_step_return")
            if name == "accelerated":
                self.witness["accelerate_step_was_skipped"] = optimizer.step_was_skipped
            return result

        return step

    def install(self, stack):
        d = self.deps
        for owner, name, observed in (
            (d.trainer, "cycle", self.loader(d.trainer.cycle)),
            (d.pipeline, "__call__", self.preprocess(d.pipeline.__call__)),
            (d.trainer, "update_policy", self.update(d.trainer.update_policy)),
            (d.policy, "forward", self.forward(d.policy.forward)),
            (d.accelerated, "step", self.step(d.accelerated.step, "accelerated")),
            (d.adam, "step", self.step(d.adam.step, "adamw")),
        ):
            stack.enter_context(patch.object(owner, name, observed))


def record_cpu_training(path: Path, context: dict, train):
    """Call one trainer once and journal observed returns into a fresh process segment.

    A normal return preserves the caller's result and writes a terminal receipt.
    During exception unwinding the last observed prefix survives. A hard kill can
    lose the in-flight prefix. Previous fsynced records remain independently readable.
    """
    from kedalion.bringup.update_journal import validate_context

    validate_context(context)
    deps = _native()
    with path.open("xb") as output:
        observer = _UpdateObserver(deps, context, output)
        observer.write(context)
        try:
            with ExitStack() as stack:
                observer.install(stack)
                result = train()
            if result is not None and type(result) is not int:
                raise ValueError("trainer returned an unknown process result")
        finally:
            observer.flush_update()
        observer.write(
            {
                "kind": "finish",
                "trainer_exit": 0 if result is None else result,
                "step": observer.last_step,
            }
        )
        return result
