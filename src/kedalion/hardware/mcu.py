"""USB link to the e-stop monitoring MCU (docs/protocols/week0-gate.md; Table 8a S1; D-08).

The MCU runs the reference firmware in hardware/mcu/ (protocol and timer: hbrelay.py). McuLink
reads its lines, `M,<m>,EN,<e>` (monitoring contact, enabling pedal) and `R,<state>,<reason>`
(the D-08 relay: LATCHED, ARMED or RUNNING; a fourth field names the request a line answers),
and writes the host heartbeat `HB` once per control period from a daemon thread; close()
writes `HB,STOP`, which opens the relay. request() sends `ARM` or `?` and waits for the reply.
The first `HB` after ARM starts the firmware's timeout; when it expires the relay opens.
The beat follows the control loop: GuardedRobot calls feed() every tick, the drivers run each
deliberate wait (an operator prompt, the thermal baseline, saving an episode) inside paused(),
and the thread stops writing `HB` once the loop has not fed the link for longer than `stale_s`
(the Table 8b HOLD bound) outside a pause. So a control process that dies, or whose loop stops
feeding the link for longer than the HOLD bound outside a deliberate pause, drops the arms onto
the pad; a hang inside a deliberate pause keeps the beat, and the followers hold their last goal
(Table 8b) until the supervising human presses the e-stop. Table 8a S1 requires the relay
timeout >= the PARK budget; Week-0 row 19 measures it on the bench, Table 8e row 8 on the rig.
arm() is the operator's explicit ARM (`python -m kedalion.hardware.mcu arm`); control processes
never send it, they only ask `?` and refuse unless the relay is armed. pyserial is imported only
when no serial object is passed, so the protocol is tested without it.
"""

from __future__ import annotations

import argparse
import contextlib
import threading
import time
from collections.abc import Iterator, Sequence
from pathlib import Path

HEARTBEAT = b"HB\n"
HEARTBEAT_STOP = b"HB,STOP\n"
ARMED_STATES = ("ARMED", "RUNNING")  # relay closed (hardware/mcu/hbrelay.py)
NS_PER_S = 1_000_000_000  # unit conversion


def _fields(line: bytes) -> list[str]:
    return line.decode("ascii", "replace").strip().split(",")


def arm(serial) -> tuple[str, str]:
    """Write `ARM`, return the reply's (state, reason). No `HB` and no `HB,STOP` follow, so an
    armed relay stays closed with its timer idle until a control process starts the beat."""
    serial.write(b"ARM\n")
    while True:
        fields = _fields(serial.readline())
        if len(fields) == 4 and fields[0] == "R" and fields[3] == "ARM":
            return fields[1], fields[2]


class McuLink:
    def __init__(self, port: str, period_s: float, stale_s: float, serial=None) -> None:
        if serial is None:
            from serial import Serial

            serial = Serial(port)  # 9600 baud default; a native-USB CDC board ignores it
        self._serial, self._lock = serial, threading.Lock()
        self._stop, self._closed, self._answered = (threading.Event() for _ in range(3))
        self._fed_ns, self._paused = time.monotonic_ns(), False
        self._stale_ns = round(stale_s * NS_PER_S)
        self._asked: str | None = None
        self._reply: tuple[str, str] | None = None
        self.monitor_closed: bool | None = None
        self.pedal_held = False  # False until the first EN,1 line
        self.relay: tuple[str, str] | None = None  # (state, reason) of the last R line
        self.relay_log: list[tuple[int, str, str]] = []  # (perf_counter_ns, state, reason)
        self.last_beat_ns: int | None = None  # perf_counter_ns just before the last HB write
        threading.Thread(target=self._read, daemon=True).start()
        self._beater = threading.Thread(target=self._beat, args=(period_s,), daemon=True)
        self._beater.start()

    @property
    def armed(self) -> bool:
        return self.relay is not None and self.relay[0] in ARMED_STATES

    def feed(self) -> None:
        """Loop progress: GuardedRobot calls it every tick."""
        self._fed_ns = time.monotonic_ns()

    @contextlib.contextmanager
    def paused(self) -> Iterator[None]:
        """An operator prompt or a planned wait: the heartbeat continues while it lasts."""
        self._paused = True
        try:
            yield
        finally:
            self._paused, self._fed_ns = False, time.monotonic_ns()

    def request(self, token: str, wait_s: float) -> tuple[str, str] | None:
        """Send `ARM` or `?`; the reply's (state, reason), or None after wait_s."""
        self._answered.clear()
        self._asked, self._reply = token, None
        self._send(token.encode("ascii") + b"\n")
        self._answered.wait(wait_s)
        return self._reply

    def _send(self, line: bytes) -> None:
        with self._lock:
            self._serial.write(line)

    def _read(self) -> None:
        while True:  # blocking reads; the daemon thread ends with the process
            line = self._serial.readline()
            if not line and self._closed.is_set():
                return
            fields = _fields(line)
            if len(fields) == 4 and fields[0] == "M" and fields[2] == "EN":
                self.monitor_closed, self.pedal_held = fields[1] == "1", fields[3] == "1"
            elif len(fields) in (3, 4) and fields[0] == "R":
                self.relay = (fields[1], fields[2])
                self.relay_log.append((time.perf_counter_ns(), fields[1], fields[2]))
                if len(fields) == 4 and fields[3] == self._asked:
                    self._reply = self.relay
                    self._answered.set()

    def _beat(self, period_s: float) -> None:
        while not self._stop.wait(period_s):
            stale = time.monotonic_ns() - self._fed_ns > self._stale_ns
            if self._paused or not stale:  # D-08: a loop that stopped feeding stops the beat
                self.last_beat_ns = time.perf_counter_ns()
                self._send(HEARTBEAT)

    def close(self) -> None:
        """A clean exit opens the D-08 relay (`HB,STOP`); SIGKILL never gets here."""
        self._stop.set()
        self._beater.join()  # no HB may follow the HB,STOP line
        self._send(HEARTBEAT_STOP)
        self._closed.set()  # the reader still takes the reply, then ends on an empty read


def _port(root: Path) -> str:
    from serial.tools import list_ports

    from kedalion.bringup.rig import bind_ports, load_port_identities

    ids = load_port_identities(root / "configs/robots/ports.yaml", section="monitor")
    return bind_ports(ids, list_ports.comports())["estop_mcu"]


def arm_command(args: argparse.Namespace) -> int:
    """The operator's ARM at the stop location: the MCU closes the D-08 relay if the monitoring
    contact is closed; the ARM button then latches the S1 self-holding relay."""
    from kedalion.bringup.hb_relay import arm_refusals

    root = Path(args.root)
    refusals = arm_refusals(root, args.supervising_human)
    for reason in refusals:
        print(f"REFUSED {reason}")
    if refusals:
        return 2  # before pyserial is imported or any port is opened
    from serial import Serial

    with Serial(_port(root)) as serial:
        state, reason = arm(serial)
    print(f"{state} {reason}")
    if state not in ARMED_STATES:
        print("not armed: release the mushroom (the monitoring contact reads open), arm again")
        return 1
    print(f"{args.supervising_human}: press the ARM button; nobody inside 0.55 m (S4, S11)")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m kedalion.hardware.mcu")
    sub = parser.add_subparsers(dest="cmd", required=True)
    arm_parser = sub.add_parser("arm", help="close the D-08 relay (the operator's explicit ARM)")
    arm_parser.add_argument("--supervising-human", required=True)
    for command in sub.choices.values():
        command.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    return {"arm": arm_command}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
