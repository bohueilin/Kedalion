"""Parse lerobot-train 0.6.1 log lines and report the Table 4c step-time measurement.

At lerobot v0.6.1 a training log line is MetricsTracker.__str__ (utils/logging_utils.py:208-217):
"step:<n> smpl:<n> ep:<n> epch:<f> loss:<f> grdn:<f> lr:<e> updt_s:<f> data_s:<f> smp/s:<n> ..."
with meter names set in scripts/lerobot_train.py:563-571. The printed step is rounded by
format_big_number (utils/utils.py:103-112), so the exact step is (line ordinal) x log_freq.
"""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

_LINE = re.compile(r"\bstep:(?P<step>\S+) smpl:\S+ ep:\S+ epch:(?P<epch>[0-9.]+) (?P<rest>.*)$")
_TOKEN = re.compile(r"(?P<key>[A-Za-z0-9_/∑]+):(?P<value>-?[0-9.]+(?:e[-+]?[0-9]+)?[KMBTQ]?)")


class Table4cConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: int
    policy_type: str
    device: str
    batch_size: int
    steps: int
    log_freq: int
    num_workers: int
    discard_steps: int
    dataloader_bound_ratio: float
    min_episodes: int
    inference_warmup: int
    inference_timed: int

    @classmethod
    def from_yaml(cls, path: Path = Path("configs/bringup/table4c.yaml")) -> Table4cConfig:
        return cls.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))


@dataclass(frozen=True)
class TrainWindow:
    step: int
    epoch: float
    update_s: float
    data_s: float

    @property
    def step_s(self) -> float:
        return self.update_s + self.data_s  # as lerobot_train.py:638 derives smp/s


def parse_train_log(text: str, log_freq: int) -> list[TrainWindow]:
    windows = []
    for line in text.splitlines():
        match = _LINE.search(line)
        if not match:
            continue
        step = (len(windows) + 1) * log_freq
        printed = match["step"]
        if printed.isdigit() and int(printed) != step:
            raise ValueError(f"log step {printed} != expected {step}: resumed or filtered log")
        tokens = {m["key"]: m["value"] for m in _TOKEN.finditer(match["rest"])}
        windows.append(
            TrainWindow(
                step=step,
                epoch=float(match["epch"]),
                update_s=float(tokens["updt_s"]),
                data_s=float(tokens["data_s"]),
            )
        )
    return windows


def step_time_report(windows: list[TrainWindow], cfg: Table4cConfig) -> dict:
    kept = [w for w in windows if w.step > cfg.discard_steps]
    if not kept:
        raise ValueError("no log windows after the discarded warm-up steps")
    update = statistics.median(w.update_s for w in kept)
    data = statistics.median(w.data_s for w in kept)
    return {
        "windows": len(kept),
        "first_step": kept[0].step,
        "last_step": kept[-1].step,
        "median_step_s": statistics.median(w.step_s for w in kept),
        "median_update_s": update,
        "median_data_s": data,
        "dataloader_bound": data > cfg.dataloader_bound_ratio * update,
    }


def aa_relative_difference(a: float, b: float) -> float:
    """|a - b| / mean(a, b): run-to-run step-time variance of two runs (Table 4c item 4)."""
    return abs(a - b) / ((a + b) / 2)
