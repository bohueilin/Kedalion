"""Appendix Table 4c: two identical lerobot-train runs (A/A) on the admitted episodes.

`uv run python -m kedalion.bringup.table4c_cli --repo-id R --dataset-root D --ledger L
 --view-receipt RECEIPT --view-receipt-sha256 DIGEST --runs-dir RUNS
 --backbone-sha256 SHA --evidence-dir E --run-id ID --seed S`
Runs lerobot-train as a subprocess (no lerobot import here) with the Hub blocked, keeps each
full log, and writes block1-03 (median step_s, run A) and block1-04 (A/A difference).
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from kedalion.bringup.admission import admitted_episodes
from kedalion.bringup.commands import offline_env, train_command
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.training_view import verify_view
from kedalion.bringup.trainlog import (
    Table4cConfig,
    aa_relative_difference,
    parse_train_log,
    step_time_report,
)


def _subprocess_runner(command: list[str], log_path: Path) -> int:
    with log_path.open("w", encoding="utf-8") as log:
        return subprocess.run(
            command, stdout=log, stderr=subprocess.STDOUT, env=offline_env(os.environ), check=False
        ).returncode


def run(
    args: argparse.Namespace, runner: Callable[[list[str], Path], int] = _subprocess_runner
) -> int:
    root = Path(args.root)
    cfg = Table4cConfig.from_yaml(root / "configs/bringup/table4c.yaml")
    try:
        episodes = admitted_episodes(Path(args.ledger))
    except (OSError, ValueError) as exc:
        print(f"training admission refused: {exc}")
        return 2
    if len(episodes) < cfg.min_episodes:
        print(f"only {len(episodes)} admitted episodes; Table 4c needs {cfg.min_episodes}")
        return 1
    runs_dir = Path(args.runs_dir)
    reports, logs = {}, {}
    for name in ("a", "b"):
        try:
            view = verify_view(
                Path(args.dataset_root),
                Path(args.ledger),
                Path(args.view_receipt),
                args.view_receipt_sha256,
                require_dense=True,
            )
            if view["selected_episode_ids"] != episodes:
                raise ValueError("view membership differs from the initially admitted episodes")
        except (OSError, ValueError, TypeError, KeyError) as exc:
            print(f"training view refused before run {name}: {exc}")
            return 2
        runs_dir.mkdir(parents=True, exist_ok=True)
        command = train_command(
            cfg,
            repo_id=args.repo_id,
            dataset_root=args.dataset_root,
            output_dir=str(runs_dir / f"t4c-{name}"),
            job_name=f"t4c-{name}",
            seed=args.seed,
            episodes=episodes,
        )
        log_path = runs_dir / f"t4c-{name}.log"
        local_command = [
            sys.executable,
            "-m",
            "kedalion.lerobot_adapters.local_act_train",
            "train",
            "--expect",
            args.backbone_sha256,
            "--",
            *command[1:],
        ]
        code = runner(local_command, log_path)
        if code != 0:
            print(f"lerobot-train run {name} exited {code}; see {log_path}")
            return 1
        logs[name] = log_path.read_text(encoding="utf-8")
        reports[name] = step_time_report(parse_train_log(logs[name], cfg.log_freq), cfg)
    difference = aa_relative_difference(
        reports["a"]["median_step_s"], reports["b"]["median_step_s"]
    )
    evidence = Path(args.evidence_dir)
    seal_measurement(
        evidence,
        {
            "table4c.json": {
                "episodes": episodes,
                "training_view": view,
                "backbone_sha256": args.backbone_sha256,
                "reports": reports,
                "aa_relative_difference": difference,
            },
            "train_logs.json": logs,
        },
    )
    common = {
        "run_id": args.run_id,
        "comparator": "record",
        "threshold": "TBD-measure",
        "label": "TBD-measure appendix Table 4c (measurement replaces Table 4b numbers)",
    }
    for criterion, unit, value in (
        ("block1-03-act-step-time", "s/step", reports["a"]["median_step_s"]),
        ("block1-04-act-step-time-aa", "fraction", difference),
    ):
        record, path = record_measurement(
            root, evidence, criterion=criterion, unit=unit, measured_value=value, **common
        )
        print(f"{record.outcome} {path.relative_to(root).as_posix()} {value:.4f}")
    print("dataloader-bound" if reports["a"]["dataloader_bound"] else "not dataloader-bound")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="table4c_cli")
    for flag in (
        "--repo-id",
        "--dataset-root",
        "--ledger",
        "--view-receipt",
        "--view-receipt-sha256",
        "--backbone-sha256",
        "--runs-dir",
        "--evidence-dir",
        "--run-id",
    ):
        parser.add_argument(flag, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--root", default=".")
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
