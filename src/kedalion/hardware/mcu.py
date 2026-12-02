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
from typing import NamedTuple

from kedalion.cleanup import WORKER_JOIN_GRACE_S, cleanup_steps

HEARTBEAT = b"HB\n"
HEARTBEAT_STOP = b"HB,STOP\n"
ARMED_STATES = ("ARMED", "RUNNING")  # relay closed (hardware/mcu/hbrelay.py)
RELAY_REPORTS = {
    ("LATCHED", "BOOT"),
    ("LATCHED", "STOP"),
    ("LATCHED", "CONTACT"),
    ("LATCHED", "TIMEOUT"),
    ("ARMED", "ARM"),
    ("RUNNING", "HB"),
}
NS_PER_S = 1_000_000_000  # unit conversion


def _fields(line: bytes) -> list[str]:
    fields = line.removesuffix(b"\n").removesuffix(b"\r").decode("ascii", "replace").split(",")
    # A partial read identifies the channel but cannot confirm a contact or relay state.
    return fields if line.endswith(b"\n") else fields[:1]


def _relay_report(fields: list[str]) -> tuple[str, str] | None:
    if fields[0] != "R" or len(fields) not in (3, 4):
        return None
    if len(fields) == 4 and fields[3] not in ("ARM", "?"):
        return None
    report = (fields[1], fields[2])
    return report if report in RELAY_REPORTS else None


def arm(serial) -> tuple[str, str] | None:
    """Write ARM once and return its validated reply, or None for an unconfirmed exchange.

    The operator CLI configures a serial read timeout. No HB or HB,STOP follows ARM.
    """
    serial.write(b"ARM\n")
    original_timeout = serial.timeout
    deadline = None if original_timeout is None else time.monotonic() + original_timeout
    try:
        while True:
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return None
                serial.timeout = remaining
            line = serial.readline()
            if not line.endswith(b"\n"):  # absent or truncated reply
                return None
            fields = _fields(line)
            if fields[0] == "R":
                reply = _relay_report(fields)
                if reply is None or (len(fields) == 4 and fields[3] == "ARM"):
                    return reply
    finally:
        if deadline is not None:
            serial.timeout = original_timeout


class _Signals(NamedTuple):
    monitor_closed: bool | None = None
    pedal_held: bool = False
    relay: tuple[str, str] | None = None


class McuLink:
    def __init__(self, port: str, period_s: float, stale_s: float, serial=None) -> None:
        self._beat_error: OSError | None = None
        self._owns_serial = serial is None
        self._lock = threading.Lock()
        self._stop, self._closed, self._answered = (threading.Event() for _ in range(3))
        self._fed_ns, self._paused = time.monotonic_ns(), False
        self._stale_ns = round(stale_s * NS_PER_S)
        self._asked: str | None = None
        self._reply: tuple[str, str] | None = None
        self._signals = _Signals()
        self.relay_log: list[tuple[int, str, str]] = []  # (perf_counter_ns, state, reason)
        self.last_beat_ns: int | None = None  # perf_counter_ns just before the last HB write
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._beater = threading.Thread(target=self._beat, args=(period_s,), daemon=True)
        if serial is None:
            from serial import Serial

            # A stalled write must release the heartbeat thread and the final STOP write.
            serial = Serial(port, write_timeout=stale_s)
        self._serial = serial
        try:
            self._reader.start()
            self._beater.start()
        except BaseException as error:
            try:
                self.close()
            except BaseException as cleanup:
                error.add_note(f"MCU startup cleanup failed: {cleanup!r}")
            raise

    @property
    def monitor_closed(self) -> bool | None:
        return self._signals.monitor_closed

    @property
    def pedal_held(self) -> bool:
        return self._signals.pedal_held

    @property
    def relay(self) -> tuple[str, str] | None:
        return self._signals.relay

    @property
    def armed(self) -> bool:
        relay = self.relay
        return relay is not None and relay[0] in ARMED_STATES

    @property
    def contact_closed_and_armed(self) -> bool:
        """Current contact and relay from the same received signal snapshot."""
        signals = self._signals
        return (
            signals.monitor_closed is True
            and signals.relay is not None
            and signals.relay[0] in ARMED_STATES
        )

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
        while True:
            if self._owns_serial and self._closed.is_set():
                return
            try:
                line = self._serial.readline()
            except OSError:
                break
            if not line:
                if self._closed.is_set():
                    return
                if self._serial.timeout is not None:
                    continue  # pyserial read timeout, no message arrived
                break  # EOF on the blocking serial connection
            fields = _fields(line)
            if fields[0] == "M":
                match fields:
                    case ["M", ("0" | "1") as contact, "EN", ("0" | "1") as pedal]:
                        self._signals = _Signals(contact == "1", pedal == "1", self.relay)
                    case _:
                        self._signals = _Signals(relay=self.relay)
            elif fields[0] == "R":
                report = _relay_report(fields)
                self._signals = self._signals._replace(relay=report)
                if report is not None:
                    self.relay_log.append((time.perf_counter_ns(), *report))
                if len(fields) == 4 and fields[3] == self._asked:
                    self._reply = report
                    self._answered.set()
            else:
                # Neither channel is identifiable, so neither cached report can confirm a cut.
                self._signals = _Signals()
        self._signals = _Signals()
        self._reply = None
        self._answered.set()

    def _beat(self, period_s: float) -> None:
        while not self._stop.wait(period_s):
            stale = time.monotonic_ns() - self._fed_ns > self._stale_ns
            if self._paused or not stale:  # D-08: a loop that stopped feeding stops the beat
                self.last_beat_ns = time.perf_counter_ns()
                try:
                    self._send(HEARTBEAT)
                except OSError as error:
                    self._beat_error = error
                    return

    def stop_heartbeat(self) -> None:
        """Stop HB and issue HB,STOP once; the commissioning capture can still read the reply."""
        if self._stop.is_set():
            return
        self._stop.set()
        if self._beater.ident is not None:
            self._beater.join(self._stale_ns / NS_PER_S + WORKER_JOIN_GRACE_S)
            if self._beater.is_alive():  # no HB may follow the HB,STOP line
                raise TimeoutError("MCU heartbeat still running; HB,STOP withheld")
        with cleanup_steps() as attempt:
            with attempt():
                if self._beat_error is not None:
                    raise self._beat_error
            with attempt():
                self._send(HEARTBEAT_STOP)

    def close(self) -> None:
        """Stop the beat and release the owned serial port even on write failure."""
        if self._closed.is_set():
            return
        with cleanup_steps() as attempt:
            with attempt():
                self.stop_heartbeat()
            self._closed.set()
            if self._owns_serial:
                with attempt():
                    if self._reader.is_alive():
                        with attempt():
                            self._serial.cancel_read()
                        self._reader.join(self._stale_ns / NS_PER_S + WORKER_JOIN_GRACE_S)
                        if self._reader.is_alive():
                            raise TimeoutError("MCU reader still running after cancel_read")
                with attempt():
                    self._serial.close()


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

    from kedalion.safety.limiter import LimitsConfig

    hold_s = LimitsConfig.from_yaml(root / "configs/safety/limits.yaml").hold.max_s
    with Serial(_port(root), timeout=hold_s) as serial:
        reply = arm(serial)
    if reply is None:
        print("REFUSED MCU ARM reply unconfirmed")
        return 1
    state, reason = reply
    print(f"{state} {reason}")
    if state not in ARMED_STATES:
        print("not armed: release the mushroom (the monitoring contact reads open), arm again")
        return 1
    print(f"{args.supervising_human}: press the ARM button; nobody inside 0.55 m (S4, S11)")
    return 0


def bench(args: argparse.Namespace) -> int:
    """Week-0 rows 18 and 19, no servo power: the relay module on the MCU outside the S1 coil
    circuit, a bench switch on the contact input, the instrument on the HB pin and relay drive."""
    from kedalion.bringup.evidence import record_measurement, seal_measurement
    from kedalion.bringup.hb_relay import (
        CHECKS_ROW,
        FIRMWARE,
        TIMEOUT_ROW,
        board_config,
        host_delay_ms,
        instrument,
        relay_checks,
    )
    from kedalion.safety.limiter import LimitsConfig
    from kedalion.safety.liveness import LivenessConfig

    root, evidence = Path(args.root), Path(args.evidence_dir)
    board = board_config(root)  # the settings copied to the board
    label, step_ms = instrument(args.instrument, args.sample_ms, args.fps)
    limits = LimitsConfig.from_yaml(root / "configs/safety/limits.yaml")
    period = 1.0 / LivenessConfig.from_yaml(root / "configs/safety/liveness.yaml").loop_hz
    link = McuLink(_port(root), period, stale_s=period)  # the beat stops one period after Enter
    seen: dict[str, object] = {}

    def ask(token: str) -> list[str] | None:
        reply = link.request(token, limits.hold.max_s)  # answered in ms; the HOLD bound caps it
        return None if reply is None else list(reply)

    def wait_for(state: str, reason: str) -> list[str] | None:
        with contextlib.suppress(KeyboardInterrupt):  # Ctrl-C ends a wait that never ends
            while link.relay != (state, reason):
                time.sleep(period)
        return None if link.relay is None else list(link.relay)

    with link.paused():  # HB flows while paused
        seen["arm"] = ask("ARM")
        seen["first_hb"] = wait_for("RUNNING", "HB")
        input("Relay drive on. Start the capture, then press Enter to stop the heartbeat: ")
    seen["timeout"] = wait_for("LATCHED", "TIMEOUT")
    host_ms = host_delay_ms(link.relay_log, link.last_beat_ns)
    with link.paused():
        input("Stop the capture. HB pin toggling, relay drive still off? Press Enter: ")
        seen["hb_while_latched"] = ask("?")
        seen["arm_again"] = ask("ARM")
        wait_for("RUNNING", "HB")
        input("Open the bench switch on the contact input, then press Enter: ")
        seen["contact_open"] = wait_for("LATCHED", "CONTACT")
        seen["monitor_closed_after_opening"] = link.monitor_closed
        seen["arm_while_open"] = ask("ARM")
        input("Close the bench switch, then press Enter: ")
        seen["contact_closed"] = ask("?")
        seen["monitor_closed_after_closing"] = link.monitor_closed
        seen["rearm"] = ask("ARM")
        wait_for("RUNNING", "HB")
    try:
        link.stop_heartbeat()
        seen["stop"] = wait_for("LATCHED", "STOP")
    finally:
        link.close()
    measured = float(input(f"{label}: ms from the last HB pin edge to the relay drive edge: "))
    failed = relay_checks(
        seen,
        measured_ms=measured,
        timeout_ms=board.HB_TIMEOUT_MS,
        poll_ms=board.POLL_MS,
        step_ms=step_ms,
    )
    files = {f"firmware_{name}": root / "hardware/mcu" / name for name in FIRMWARE}
    files |= {f"attach_{k}_{Path(p).name}": Path(p) for k, p in enumerate(args.attach)}
    result = {"seen": seen, "failed": failed, "measured_ms": measured, "host_ms": host_ms}
    result |= {"instrument": label, "step_ms": step_ms, "relay_log": link.relay_log}
    result |= {"timeout_ms": board.HB_TIMEOUT_MS, "poll_ms": board.POLL_MS}
    seal_measurement(evidence, {"bench.json": result}, files)
    rows = (
        (CHECKS_ROW, 0.0, "==", "failed checks", float(len(failed))),
        (TIMEOUT_ROW, 1000.0 * limits.park.timeout_s, ">=", "ms", measured),  # Table 8a S1
    )
    outcomes = []
    for criterion, threshold, comparator, unit, value in rows:
        record, path = record_measurement(
            root,
            evidence,
            criterion=criterion,
            threshold=threshold,
            comparator=comparator,
            unit=unit,
            label=f"computed appendix Table 8a S1, D-08; {label}",
            measured_value=value,
            run_id=args.run_id,
        )
        print(f"{record.outcome} {path.as_posix()}")
        outcomes.append(record.outcome)
    print(f"failed checks: {failed}; host-observed {host_ms} ms")
    return 0 if outcomes == ["PASS", "PASS"] else 1


def main(argv: Sequence[str] | None = None) -> int:
    from kedalion.bringup.hb_relay import INSTRUMENTS, instrument

    parser = argparse.ArgumentParser(prog="python -m kedalion.hardware.mcu")
    sub = parser.add_subparsers(dest="cmd", required=True)
    arm_parser = sub.add_parser("arm", help="close the D-08 relay (the operator's explicit ARM)")
    arm_parser.add_argument("--supervising-human", required=True)
    bench_parser = sub.add_parser("bench", help="Week-0 rows 18 and 19 (no servo power)")
    for flag in ("--evidence-dir", "--run-id"):
        bench_parser.add_argument(flag, required=True)
    bench_parser.add_argument("--instrument", required=True, choices=INSTRUMENTS)
    bench_parser.add_argument("--sample-ms", type=float)
    bench_parser.add_argument("--fps", type=float)
    bench_parser.add_argument("--attach", action="append", required=True)
    for command in sub.choices.values():
        command.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    if args.cmd == "bench":
        try:
            instrument(args.instrument, args.sample_ms, args.fps)
        except ValueError as error:
            parser.error(str(error))
    return {"arm": arm_command, "bench": bench}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
