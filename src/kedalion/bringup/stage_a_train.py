"""Launch one fresh local Stage A ACT run on the same inputs verified for collection coverage."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from kedalion.bringup.commands import offline_env
from kedalion.bringup.stage_a_coverage import coverage_report
from kedalion.bringup.training_view import _path, _publish, _read
from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads
from kedalion.lerobot_adapters.local_act_train import inspect_cached
from kedalion.sim.replay_index import publish_new


def _now():
    return datetime.now(UTC).isoformat()


def _weights(expected):
    import torch
    from torchvision import models

    return inspect_cached(
        Path(torch.hub.get_dir()), models.ResNet18_Weights.IMAGENET1K_V1.url, expected
    )


def _run(command, log, env):
    return subprocess.run(
        command, stdout=log, stderr=subprocess.STDOUT, env=env, check=False
    ).returncode


def _command(root, output, repo_id, episodes, backbone, seed, steps):
    # These are the handoff step 38 Stage A flags: Table 4a ACT, fresh processors,
    # a pinned local ImageNet initializer and the complete Gate 1 PASS selection.
    ids = ",".join(map(str, episodes))
    return [
        sys.executable,
        "-m",
        "kedalion.lerobot_adapters.local_act_train",
        "train",
        "--expect",
        backbone,
        "--",
        "--policy.type=act",
        "--policy.device=mps",
        "--policy.push_to_hub=false",
        "--wandb.enable=false",
        f"--dataset.repo_id={repo_id}",
        f"--dataset.root={root}",
        f"--dataset.episodes=[{ids}]",
        "--dataset.eval_split=0",
        "--batch_size=8",
        f"--steps={steps}",
        "--save_freq=5000",
        "--policy.chunk_size=50",
        "--policy.n_action_steps=25",
        f"--output_dir={output}",
        "--job_name=stage-a",
        f"--seed={seed}",
    ]


def launch(
    *,
    dataset_root,
    output_dir,
    session_dir,
    receipt,
    receipt_sha256,
    cell_plan,
    cell_plan_sha256,
    metadata_sha256,
    backbone_sha256,
    seed,
    steps,
    root=Path("."),
    runner=_run,
    check_weights=_weights,
):
    """Return the observed child exit code. An exception before observing exit propagates."""
    dataset_root, session_dir, output_dir, receipt, cell_plan = map(
        _path, (dataset_root, session_dir, output_dir, receipt, cell_plan)
    )
    attempt_dir = output_dir.with_name(output_dir.name + ".attempt")
    if any(
        p.is_relative_to(source)
        for p in (output_dir, attempt_dir)
        for source in (dataset_root, session_dir, receipt.parent)
    ):
        raise ValueError("training outputs must be outside source archives")
    if not output_dir.parent.is_dir():
        raise ValueError("the local runs directory must exist")
    for path in (output_dir, attempt_dir):
        if path.exists() or path.is_symlink():
            raise FileExistsError(path)
    if type(seed) is not int or type(steps) is not int or steps <= 0:
        raise ValueError("supply an integer seed and a positive step count")
    if not re.fullmatch("[0-9a-f]{64}", backbone_sha256):
        raise ValueError("supply the retained full backbone SHA-256")
    report = coverage_report(
        dataset_root,
        session_dir,
        receipt,
        receipt_sha256,
        cell_plan,
        cell_plan_sha256,
        metadata_sha256,
        root,
    )
    if not report["meets_coverage"]:
        raise ValueError(
            "Stage A collection coverage is insufficient: "
            + ", ".join(cell for cell, counts in report["per_cell"].items() if counts["shortfall"])
        )
    pins = {
        "training-view.json": (receipt, receipt_sha256),
        "cell-plan.json": (cell_plan, cell_plan_sha256),
        "session_metadata.json": (session_dir / "session_metadata.json", metadata_sha256),
    }
    inputs = {}
    for name, (path, digest) in pins.items():
        raw = _read(path)
        if sha256_hex(raw) != digest:
            raise ValueError(f"{name} changed after preflight")
        inputs[name] = raw
    inputs["coverage.json"] = canonical_json_line(report)
    repo_id = strict_json_loads(inputs["session_metadata.json"]).get("dataset_repo_id")
    if (
        not isinstance(repo_id, str)
        or repo_id == "TBD-measure"
        or not re.fullmatch(r"(?:[\w-][\w.-]*/)?[\w-][\w.-]*", repo_id)
    ):
        raise ValueError("the pinned collection metadata must name the original dataset repository")
    weights = check_weights(backbone_sha256)
    if weights["sha256"] != backbone_sha256:
        raise ValueError("checked backbone differs from supplied digest")
    command = _command(
        dataset_root,
        output_dir,
        repo_id,
        report["selected_episode_ids"],
        backbone_sha256,
        seed,
        steps,
    )
    attempted = canonical_json_line(
        {
            "schema_id": "kedalion.stage-a-attempt.v1",
            "reserved_at_utc": _now(),
            "argv": command,
            "seed": seed,
            "steps": steps,
            "backbone": weights,
            "input_sha256": {n: sha256_hex(b) for n, b in inputs.items()},
        }
    )
    # Expose a complete reservation before invoking any trainer. Concurrent launches to the
    # same output compete for this permanent sibling, independent of the trainer output itself.
    with TemporaryDirectory(dir=output_dir.parent, prefix=".stage-a-") as tmp:
        pending = Path(tmp) / "attempt"
        pending.mkdir(mode=0o700)
        for name, data in (inputs | {"attempt.json": attempted}).items():
            with (pending / name).open("xb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
        if output_dir.exists() or output_dir.is_symlink():
            raise FileExistsError(output_dir)
        _publish(pending, attempt_dir)
    log_path = attempt_dir / "trainer.log"
    result = {
        "schema_id": "kedalion.stage-a-result.v1",
        "attempt_sha256": sha256_hex(attempted),
        "returncode": None,
    }
    try:
        with log_path.open("xb") as log:
            code = runner(command, log, offline_env(os.environ))
        result.update(outcome="PROCESS_RETURNED", returncode=code)
        return code
    except BaseException as exc:
        result.update(
            outcome="LAUNCHER_EXCEPTION", exception_type=type(exc).__name__, message=str(exc)
        )
        raise
    finally:
        result["finished_at_utc"] = _now()
        result["log_sha256"] = None
        if log_path.is_file():
            with log_path.open("rb") as log:
                result["log_sha256"] = hashlib.file_digest(log, "sha256").hexdigest()
        publish_new(attempt_dir / "result.json", canonical_json_line(result))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dataset-root", "output-dir", "session-dir", "receipt", "cell-plan"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    for name in ("receipt-sha256", "cell-plan-sha256", "metadata-sha256", "backbone-sha256"):
        parser.add_argument(f"--{name}", required=True)
    for name in ("seed", "steps"):
        parser.add_argument(f"--{name}", type=int, required=True)
    parser.add_argument("--root", type=Path, default=Path("."))
    try:
        code = launch(**vars(parser.parse_args(argv)))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Stage A training refused or interrupted: {exc}", file=sys.stderr)
        return 2
    return 128 - code if code < 0 else code


if __name__ == "__main__":
    raise SystemExit(main())
