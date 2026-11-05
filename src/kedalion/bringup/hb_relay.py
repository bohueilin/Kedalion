"""Week-0 rows 18 and 19: the D-08 heartbeat relay on the bench (appendix Table 8a S1; D-08).

The bench (`python -m kedalion.hardware.mcu bench`) drives the reference firmware in
hardware/mcu/ through the phases of EXPECTED and keeps what the MCU reported after each one.
relay_checks names every phase that differs and checks the instrument's delay from the last HB
edge to the relay drive edge against the firmware's configured timeout, with one loop pass and
one instrument step of slack. Row 19 compares the same delay with the PARK budget (Table 8a S1:
a heartbeat relay timeout >= the PARK budget, never 250 ms). arm_refusals gates the operator's
ARM command: a named supervising human (S11) and both bench rows PASS.
"""

from __future__ import annotations

import importlib.util
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType

from kedalion.bringup.gate import week0_status

CHECKS_ROW = "week0-18-hb-relay-checks"
TIMEOUT_ROW = "week0-19-hb-relay-timeout"
BOARD_CONFIG = Path("hardware/mcu/board_config.py")
FIRMWARE = ("hbrelay.py", "board_config.py", "main.py")
INSTRUMENTS = ("scope", "logic-analyzer", "phone-video")
EXPECTED: dict[str, object] = {
    "arm": ("ARMED", "ARM"),
    "first_hb": ("RUNNING", "HB"),
    "timeout": ("LATCHED", "TIMEOUT"),
    "hb_while_latched": ("LATCHED", "TIMEOUT"),
    "arm_again": ("ARMED", "ARM"),
    "contact_open": ("LATCHED", "CONTACT"),
    "monitor_closed_after_opening": False,
    "arm_while_open": ("LATCHED", "CONTACT"),
    "contact_closed": ("LATCHED", "CONTACT"),
    "monitor_closed_after_closing": True,
    "rearm": ("ARMED", "ARM"),
    "stop": ("LATCHED", "STOP"),
}


def board_config(root: Path) -> ModuleType:
    """The firmware's board settings, loaded from the file that is copied to the board."""
    spec = importlib.util.spec_from_file_location("mcu_board_config", Path(root) / BOARD_CONFIG)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def instrument(name: str, sample_ms: float | None, fps: float | None) -> tuple[str, float]:
    """The record label's instrument and its resolution in ms (a video frame, or a sample)."""
    if name == "phone-video":
        if not fps:
            raise ValueError("--instrument phone-video needs --fps")
        return f"phone video at {fps:g} fps", 1000.0 / fps
    if name not in INSTRUMENTS or not sample_ms:
        raise ValueError(f"--instrument {name} needs --sample-ms")
    return f"{name.replace('-', ' ')}, {sample_ms:g} ms per sample", sample_ms


def host_delay_ms(log: Sequence[tuple[int, str, str]], last_beat_ns: int | None) -> float | None:
    """Host-observed ms from the last HB write to the R,LATCHED,TIMEOUT line (USB included)."""
    if last_beat_ns is None:
        return None
    for t_ns, state, reason in log:
        if (state, reason) == ("LATCHED", "TIMEOUT") and t_ns > last_beat_ns:
            return (t_ns - last_beat_ns) / 1_000_000
    return None


def relay_checks(
    seen: Mapping[str, object], *, measured_ms: float, timeout_ms: int, poll_ms: int, step_ms: float
) -> list[str]:
    """Names of the failed checks, in phase order; [] when every phase and the delay agree."""

    def plain(value: object) -> object:
        return tuple(value) if isinstance(value, list) else value

    failed = [phase for phase, want in EXPECTED.items() if plain(seen.get(phase)) != want]
    if not measured_ms <= timeout_ms + poll_ms + step_ms:
        failed.append("within_configured_timeout")
    return failed


def arm_refusals(root: Path, supervising_human: str | None) -> list[str]:
    """Reasons the operator's ARM is refused; [] when it may be sent."""
    reasons = [] if (supervising_human or "").strip() else ["no supervising human named (S11)"]
    rows = {row.criterion: row for row in week0_status(Path(root))[1]}
    for criterion in (CHECKS_ROW, TIMEOUT_ROW):
        if not rows[criterion].closed:
            reasons.append(f"{criterion}: {rows[criterion].status}")
    return reasons
