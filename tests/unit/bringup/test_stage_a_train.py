"""The Stage A subprocess receives exactly the selection whose original inputs it retains."""

import json
import sys
import threading

import pytest

from kedalion.evidence.canonical import sha256_hex
from tests.unit.bringup.test_stage_a_coverage import archive as archive
from tests.unit.bringup.test_stage_a_coverage import changed_metadata
from tests.unit.bringup.test_training_view import inputs as inputs


@pytest.fixture
def job(archive, tmp_path):
    # The real recording session and the sibling runs archive occupy separate directories.
    session = tmp_path / "session"
    session.mkdir()
    for name in ("gate1_ledger.jsonl", "photometric_lock.json", "sidecar", "session_metadata.json"):
        (tmp_path / name).rename(session / name)
    archive["session_dir"] = session
    (tmp_path / "runs").mkdir()
    kwargs = archive | {
        "output_dir": tmp_path / "runs/stage-a",
        "steps": 20000,
        "seed": 17,
        "backbone_sha256": "1" * 64,
    }
    return kwargs


def checker(expected):
    assert expected == "1" * 64
    return {
        "weights": "ResNet18_Weights.IMAGENET1K_V1",
        "file": "resnet18-f37072fd.pth",
        "sha256": expected,
        "bytes": 123,
    }


def launch(job, runner, check=checker):
    from kedalion.bringup.stage_a_train import launch

    return launch(**job, runner=runner, check_weights=check)


def receipt(job):
    return job["output_dir"].with_suffix(".attempt")


def test_stage_a_launch_preserves_verified_inputs_and_exact_actual_subprocess(job):
    attempt = receipt(job)
    ids = ",".join(map(str, range(1, 101)))
    expected = [
        sys.executable,
        "-m",
        "kedalion.lerobot_adapters.local_act_train",
        "train",
        "--expect",
        job["backbone_sha256"],
        "--",
        "--policy.type=act",
        "--policy.device=mps",
        "--policy.push_to_hub=false",
        "--wandb.enable=false",
        "--dataset.repo_id=local/synthetic",
        f"--dataset.root={job['dataset_root']}",
        f"--dataset.episodes=[{ids}]",
        "--dataset.eval_split=0",
        "--batch_size=8",
        "--steps=20000",
        "--save_freq=5000",
        "--policy.chunk_size=50",
        "--policy.n_action_steps=25",
        f"--output_dir={job['output_dir']}",
        "--job_name=stage-a",
        "--seed=17",
    ]

    def run(command, log, env):
        assert command == expected
        assert (
            env["HF_HUB_OFFLINE"] == "1"
            and "HF_TOKEN" not in env
            and "HUGGING_FACE_HUB_TOKEN" not in env
        )
        assert (attempt / "training-view.json").read_bytes() == job["receipt"].read_bytes()
        assert (attempt / "cell-plan.json").read_bytes() == job["cell_plan"].read_bytes()
        archived = json.loads((attempt / "coverage.json").read_bytes())
        assert archived["selected_episode_ids"] == list(range(1, 101))
        entry = json.loads((attempt / "attempt.json").read_bytes())
        assert entry["argv"] == command and entry["seed"] == 17 and entry["steps"] == 20000
        assert entry["backbone"] == checker(job["backbone_sha256"])
        assert entry["input_sha256"]["coverage.json"] == sha256_hex(
            (attempt / "coverage.json").read_bytes()
        )
        assert "TOKEN" not in (attempt / "attempt.json").read_text()
        assert not (attempt / "result.json").exists() and not job["output_dir"].exists()
        job["output_dir"].mkdir()
        log.write(b"synthetic trainer\n")
        return 0

    assert launch(job, run) == 0
    result = json.loads((attempt / "result.json").read_bytes())
    assert result["returncode"] == 0 and result["outcome"] == "PROCESS_RETURNED"
    assert result["attempt_sha256"] == sha256_hex((attempt / "attempt.json").read_bytes())
    assert result["log_sha256"] == sha256_hex(b"synthetic trainer\n")


@pytest.mark.parametrize(
    "bad",
    [
        "coverage",
        "wrong_view",
        "weights",
        "existing_run",
        "inside_dataset",
        "wrong_seed",
        "wrong_steps",
    ],
)
def test_refuses_before_reservation_or_trainer(job, bad):
    if bad == "coverage":
        changed_metadata(
            job,
            lambda m: m["episode_cells"].update(
                episodes={str(i): "recorded-0" for i in range(101)}
            ),
            repin=True,
        )
    elif bad == "wrong_view":
        job["receipt_sha256"] = "0" * 64
    elif bad == "existing_run":
        job["output_dir"].mkdir()
    elif bad == "inside_dataset":
        job["output_dir"] = job["dataset_root"] / "bad"
    elif bad == "wrong_seed":
        job["seed"] = True
    elif bad == "wrong_steps":
        job["steps"] = 0

    def check(pin):
        if bad == "weights":
            raise ValueError("missing backbone")
        return checker(pin)

    with pytest.raises((ValueError, OSError)):
        launch(job, lambda *_: pytest.fail("unexpected trainer"), check)
    assert not receipt(job).exists()


@pytest.mark.parametrize("fault", [7, -9, "spawn", "interrupt"])
def test_preserves_actual_nonzero_return_or_launch_exception_and_never_reuses_attempt(job, fault):
    attempt = receipt(job)

    def fail(command, log, env):
        log.write(b"partial")
        if fault == "spawn":
            raise OSError("could not start child")
        if fault == "interrupt":
            raise KeyboardInterrupt()
        return fault

    if isinstance(fault, int):
        assert launch(job, fail) == fault
    else:
        with pytest.raises(OSError if fault == "spawn" else KeyboardInterrupt):
            launch(job, fail)
    raw = (attempt / "result.json").read_bytes()
    result = json.loads(raw)
    if isinstance(fault, int):
        assert result["outcome"] == "PROCESS_RETURNED" and result["returncode"] == fault
    else:
        assert result["outcome"] == "LAUNCHER_EXCEPTION" and result["returncode"] is None
        assert result["exception_type"] == ("OSError" if fault == "spawn" else "KeyboardInterrupt")
    assert result["log_sha256"] == sha256_hex(b"partial")
    with pytest.raises(FileExistsError):
        launch(job, lambda *_: pytest.fail("unexpected retry"))
    assert (attempt / "result.json").read_bytes() == raw


def test_two_launchers_with_one_output_reserve_exactly_one_process(job):
    barrier = threading.Barrier(2)
    outcomes = []

    def checked(pin):
        barrier.wait(timeout=5)
        return checker(pin)

    def work():
        try:
            outcomes.append(launch(job, lambda *_: 0, check=checked))
        except FileExistsError:
            outcomes.append("occupied")

    workers = [threading.Thread(target=work) for _ in range(2)]
    for t in workers:
        t.start()
    for t in workers:
        t.join(10)
    assert sorted(map(str, outcomes)) == ["0", "occupied"]
    assert json.loads((receipt(job) / "result.json").read_bytes())["returncode"] == 0


def test_loader_accepts_an_original_local_bare_repo_name(job):
    changed_metadata(job, lambda m: m.update(dataset_repo_id="task1_original"))

    def runner(command, log, env):
        assert "--dataset.repo_id=task1_original" in command
        return 0

    assert launch(job, runner) == 0


def test_incomplete_attempt_after_abrupt_worker_exit_remains_permanently_visible(job):
    import os
    import subprocess

    flags = []
    for key, v in job.items():
        flags.extend(["--" + key.replace("_", "-"), str(v)])
    code = """
import os, sys
from kedalion.bringup import stage_a_train as module
real=module.launch
def wrapper(**kw):
    def stop(command, log, env):
        log.write(b'partial output'); log.flush()
        os._exit(73)
    return real(**kw,runner=stop,check_weights=lambda pin: {"sha256":pin})
module.launch=wrapper
raise SystemExit(module.main(sys.argv[1:]))
"""
    proc = subprocess.run(
        [sys.executable, "-c", code, *flags], env=os.environ.copy(), capture_output=True
    )
    assert proc.returncode == 73, proc.stderr
    folder = receipt(job)
    assert (folder / "attempt.json").is_file() and not (folder / "result.json").exists()
    assert (folder / "trainer.log").read_bytes() == b"partial output"
    with pytest.raises(FileExistsError):
        launch(job, lambda *_: pytest.fail("unexpected duplicate launch"))
