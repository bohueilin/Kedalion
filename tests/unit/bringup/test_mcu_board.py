"""hardware/mcu stays in the MicroPython subset of hardware/mcu/README.md, and the board's
heartbeat timeout covers the PARK budget (appendix Table 8a S1)."""

import ast
import importlib.util
from pathlib import Path

import pytest

from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig

REPO = Path(__file__).resolve().parents[3]
MCU = REPO / "hardware" / "mcu"
ALLOWED_IMPORTS = {
    "board_config.py": set(),
    "hbrelay.py": set(),
    "main.py": {"board_config", "hbrelay", "machine", "select", "sys", "time"},
}
FORBIDDEN = (
    ast.JoinedStr,
    ast.AnnAssign,
    ast.Match,
    ast.NamedExpr,
    ast.AsyncFunctionDef,
    ast.AsyncFor,
    ast.AsyncWith,
    ast.Await,
    ast.TryStar,
)


def subset_violations(source: str, allowed: set[str]) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, FORBIDDEN):
            found.append(type(node).__name__)
        elif isinstance(node, ast.Import):
            found += [alias.name for alias in node.names if alias.name not in allowed]
        elif isinstance(node, ast.ImportFrom) and node.module not in allowed:
            found.append(str(node.module))
        elif isinstance(node, ast.FunctionDef | ast.ClassDef) and node.decorator_list:
            found.append("decorator")
        elif isinstance(node, ast.arg) and node.annotation is not None:
            found.append("annotation")
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            if isinstance(node.left, ast.Constant) and isinstance(node.left.value, str):
                found.append("%-format")
        elif isinstance(node, ast.Attribute) and node.attr == "format":
            found.append("str.format")
        if isinstance(node, ast.FunctionDef) and node.returns is not None:
            found.append("annotation")
    return found


def board_config():
    spec = importlib.util.spec_from_file_location("mcu_board_config", MCU / "board_config.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("name", sorted(ALLOWED_IMPORTS))
def test_firmware_file_stays_in_the_micropython_subset(name):
    source = (MCU / name).read_text(encoding="utf-8")
    assert subset_violations(source, ALLOWED_IMPORTS[name]) == []


def test_the_checker_flags_planted_violations():
    planted = (
        "from __future__ import annotations\n"
        "import json\n"
        "@decorator\n"
        "def f(x: int) -> str:\n"
        "    y: int = 1\n"
        "    return f'{x}' + '%d' % y + '{}'.format(y)\n"
    )
    assert sorted(subset_violations(planted, set())) == sorted(
        [
            "__future__",
            "json",
            "decorator",
            "annotation",
            "annotation",
            "AnnAssign",
            "JoinedStr",
            "%-format",
            "str.format",
        ]
    )


def test_the_board_timeout_covers_the_park_budget_and_two_control_periods():
    cfg = board_config()
    park_ms = 1000 * LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml").park.timeout_s
    period_ms = 1000 / LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml").loop_hz
    assert cfg.HB_TIMEOUT_MS >= park_ms + 2 * period_ms  # Table 8a S1; row 8 times from the kill
    assert 0 < cfg.POLL_MS < period_ms


def test_the_board_pins_are_distinct_the_levels_binary_and_the_relay_active_high():
    cfg = board_config()
    assert len({cfg.CONTACT_PIN, cfg.PEDAL_PIN, cfg.RELAY_PIN, cfg.HB_PIN}) == 4
    assert {cfg.CONTACT_CLOSED, cfg.PEDAL_HELD} <= {0, 1}
    assert (cfg.RELAY_ON, cfg.RELAY_OFF) == (1, 0)  # a board in reset or unpowered drives no relay
