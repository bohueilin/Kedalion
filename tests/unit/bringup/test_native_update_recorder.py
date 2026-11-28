"""Check the native recorder at the same call boundaries used by the CPU trainer."""

import json
from types import SimpleNamespace

import numpy as np
import pytest


def context():
    return {
        "kind": "start",
        "schema_id": "kedalion.optimizer-journal.v1",
        "scope": "SIMULATION_ONLY",
        "attempt_sha256": "a" * 64,
        "selected_view_sha256": "b" * 64,
        "original_parquet_sha256": "c" * 64,
        "process_id": "synthetic-run-1",
        "start_step": 0,
        "end_step": 2,
        "parent_checkpoint_sha256": None,
        "selected_episodes": [1],
        "batch_size": 1,
        "chunk_size": 2,
    }


def read(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


class Tensor:
    def __init__(self, data):
        self.data = np.array(data)
        self.dtype = "torch." + self.data.dtype.name
        self.shape = self.data.shape

    def detach(self):
        return self

    def contiguous(self):
        return self

    def cpu(self):
        return self

    def numpy(self):
        return self.data

    def tolist(self):
        return self.data.tolist()


@pytest.fixture
def native(monkeypatch):
    from kedalion.lerobot_adapters import native_update_recorder as recorder

    state = SimpleNamespace(workers=0, device="cpu", world=1, prior=0, trap=None)
    raw = {
        key: Tensor(value)
        for key, value in {
            "index": [7],
            "episode_index": [1],
            "frame_index": [0],
            "observation.state": [[1.0]],
            "action": [[[2.0], [3.0]]],
            "action_is_pad": [[False, False]],
        }.items()
    }

    class Pipeline:
        def __call__(self, batch):
            return {key: value for key, value in batch.items() if key != "frame_index"}

    class Policy:
        def forward(self, batch):
            return np.float32(1.25), {}

    class Adam:
        def step(self):
            if state.trap == "adam":
                raise RuntimeError("planted interrupted AdamW")

    class Accelerated:
        step_was_skipped = False

        def __init__(self):
            self.optimizer = Adam()

        def step(self):
            self.optimizer.step()

    def update(train_metrics, policy, batch, optimizer, grad_clip_norm, accelerator=None):
        policy.forward(batch.copy() if state.trap == "different" else batch)
        optimizer.step()
        return train_metrics, {}

    trainer = SimpleNamespace(cycle=iter, update_policy=update)
    deps = SimpleNamespace(
        trainer=trainer,
        pipeline=Pipeline,
        policy=Policy,
        accelerated=Accelerated,
        adam=Adam,
        is_tensor=lambda value: isinstance(value, Tensor),
    )
    monkeypatch.setattr(recorder, "_native", lambda: deps)

    class Loader:
        @property
        def num_workers(self):
            return state.workers

        def __iter__(self):
            yield raw
            yield raw

    def run(count=2):
        accelerator = SimpleNamespace(
            device=SimpleNamespace(type=state.device), num_processes=state.world
        )
        metrics = SimpleNamespace(steps=state.prior)
        batches = trainer.cycle(Loader())
        policy, optimizer = Policy(), Accelerated()
        for _ in range(count):
            batch = Pipeline()(next(batches))
            trainer.update_policy(metrics, policy, batch, optimizer, 1, accelerator=accelerator)
            metrics.steps += 1
        return 0

    return recorder, state, deps, run


def test_native_multistep_joins_batches_in_order_and_preserves_repeated_rows(tmp_path, native):
    recorder, _, deps, run = native
    previous = deps.trainer.update_policy
    path = tmp_path / "updates.jsonl"
    assert recorder.record_cpu_training(path, context(), run) == 0
    start, one, two, finish = read(path)
    assert start == context()
    assert [row["step"] for row in (one, two)] == [1, 2]
    assert finish == {"kind": "finish", "trainer_exit": 0, "step": 2}
    assert deps.trainer.update_policy is previous
    for row in (one, two):
        witness = row["witness"]
        assert witness["rows"] == [
            {
                "episode_index": 1,
                "frame_index": 0,
                "index": 7,
                "raw_observation_state": [1.0],
                "raw_target_sequence": [[2.0], [3.0]],
                "action_is_pad": [False, False],
            }
        ]
        assert witness["identity_fields_at_forward"]["frame_index"] is None
        assert witness["events"] == [
            "preprocessor_returned",
            "update_enter",
            "forward_enter",
            "forward_return",
            "accelerated_step_enter",
            "adamw_step_enter",
            "adamw_step_return",
            "accelerated_step_return",
            "update_return",
        ]
        assert witness["forward_tensors"] == witness["processed_tensors"]
        assert witness["loss"] == 1.25
        assert witness["runtime"] == {"device": "cpu", "num_processes": 1, "num_workers": 0}


def test_interruption_preserves_prefix_without_final_receipt_and_restores_all_hooks(
    tmp_path, native
):
    recorder, state, deps, run = native
    previous = (
        deps.pipeline.__call__,
        deps.policy.forward,
        deps.adam.step,
        deps.accelerated.step,
        deps.trainer.update_policy,
        deps.trainer.cycle,
    )
    state.trap = "adam"
    path = tmp_path / "partial.jsonl"
    with pytest.raises(RuntimeError, match="interrupted AdamW"):
        recorder.record_cpu_training(path, context(), run)
    start, interrupted = read(path)
    assert start == context()
    assert interrupted["step"] == 1
    assert interrupted["witness"]["events"][-1] == "adamw_step_enter"
    assert (
        deps.pipeline.__call__,
        deps.policy.forward,
        deps.adam.step,
        deps.accelerated.step,
        deps.trainer.update_policy,
        deps.trainer.cycle,
    ) == previous
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        recorder.record_cpu_training(path, context(), lambda: pytest.fail("overwrote journal"))
    assert path.read_bytes() == before


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("workers", 2, "zero workers"),
        ("world", 2, "single-process CPU"),
        ("device", "mps", "single-process CPU"),
        ("prior", 1, "step"),
        ("trap", "different", "batch"),
    ],
)
def test_runtime_or_batch_mismatch_never_creates_completed_receipt(
    tmp_path, native, field, value, reason
):
    recorder, state, _, run = native
    setattr(state, field, value)
    path = tmp_path / "bad.jsonl"
    with pytest.raises(ValueError, match=reason):
        recorder.record_cpu_training(path, context(), run)
    assert all(row["kind"] != "finish" for row in read(path))
    assert all(
        "update_return" not in row.get("witness", {}).get("events", []) for row in read(path)
    )


def test_resume_uses_numeric_trainer_step_and_preserves_parent(tmp_path, native):
    recorder, state, _, run = native
    path = tmp_path / "resume.jsonl"
    header = context() | {"start_step": 1, "parent_checkpoint_sha256": "d" * 64}
    state.prior = 1
    recorder.record_cpu_training(path, header, lambda: run(1))
    start, update, finish = read(path)
    assert start == header
    assert update["step"] == finish["step"] == 2
