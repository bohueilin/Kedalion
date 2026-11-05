"""Week-0 hardware captures: e-stop trace, firmware census, bus benchmark, 10-minute soak and
the velocity-unit check.

Run as `uv run python -m kedalion.lerobot_adapters.week0_hw <command> ...` from Terminal.app.
None of these commands enables servo torque: buses are opened with open_feetech_bus (handshake
only) and read Present_Position, Present_Velocity or EPROM registers; robot.connect() is never
called. `estop` produces the e-stop evidence; `firmware`, `bench`, `soak` and `velocity` refuse
to apply servo power until both Week-0 e-stop rows pass and a supervising human is named (plan
rule 4). `bench` also keeps each follower bus's healthy p99.9 as a record that the Block-1
drivers turn into the Table 5 serial timeout with G5's configs/safety/liveness.yaml.
"""

from __future__ import annotations

import sys
from pathlib import Path

from serial.tools import list_ports

from kedalion.bringup.evidence import record_measurement
from kedalion.bringup.rig import bind_ports, load_port_identities

FOLLOWERS = ("follower_left", "follower_right")
ALL_BUSES = ("follower_left", "follower_right", "leader_left", "leader_right")


def _confirm(prompt: str) -> None:
    if input(f"{prompt} [type yes] ").strip() != "yes":
        sys.exit("aborted by operator")


def _ports(root: Path, names) -> dict[str, str]:
    ids = load_port_identities(root / "configs/robots/ports.yaml")
    return bind_ports({n: ids[n] for n in names}, list_ports.comports())


def _record(root, evidence, write_to=None, **fields) -> str:
    record, path = record_measurement(root, evidence, write_to=write_to, **fields)
    print(f"{record.outcome} {path.as_posix()}")
    return record.outcome
