"""USB link to the e-stop monitoring MCU (docs/protocols/week0-gate.md; Table 8a S1; D-08).

McuLink reads the MCU's `M,<m>,EN,<e>` lines (monitoring contact, enabling pedal) and writes the
host heartbeat `HB` once per control period from a daemon thread; close() writes `HB,STOP`. The
MCU firmware (Task 7.44 adds a reference version under hardware/mcu/) starts its heartbeat
timeout at the first `HB` and opens the D-08 heartbeat relay at `HB,STOP` or on the timeout.
The beat follows the control loop: GuardedRobot calls feed() every tick, the drivers run each
deliberate wait (an operator prompt, the thermal baseline, saving an episode) inside paused(),
and the thread stops writing `HB` once the loop has not fed the link for longer than `stale_s`
(the Table 8b HOLD bound) outside a pause. So a control process that dies, or whose loop stops
feeding the link for longer than the HOLD bound outside a deliberate pause, drops the arms onto
the pad; a hang inside a deliberate pause keeps the beat, and the followers hold their last goal
(Table 8b) until the supervising human presses the e-stop. Table 8a S1 requires the relay
timeout >= the PARK budget; Table 8e row 8 measures it.
"""

from __future__ import annotations

import contextlib
import threading
import time
from collections.abc import Iterator

from serial import Serial

HEARTBEAT = b"HB\n"
HEARTBEAT_STOP = b"HB,STOP\n"
NS_PER_S = 1_000_000_000  # unit conversion


class McuLink:
    def __init__(self, port: str, period_s: float, stale_s: float) -> None:
        self._serial = Serial(port)  # 9600 baud default; a native-USB CDC board ignores it
        self._stop = threading.Event()
        self._fed_ns, self._paused = time.monotonic_ns(), False
        self._stale_ns = round(stale_s * NS_PER_S)
        self.monitor_closed: bool | None = None
        self.pedal_held = False  # False until the first EN,1 line
        threading.Thread(target=self._read, daemon=True).start()
        self._beater = threading.Thread(target=self._beat, args=(period_s,), daemon=True)
        self._beater.start()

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

    def _read(self) -> None:
        while not self._stop.is_set():  # blocking reads; the daemon thread ends with the process
            fields = self._serial.readline().decode("ascii", "replace").strip().split(",")
            if len(fields) == 4 and fields[0] == "M" and fields[2] == "EN":
                self.monitor_closed, self.pedal_held = fields[1] == "1", fields[3] == "1"

    def _beat(self, period_s: float) -> None:
        while not self._stop.wait(period_s):
            stale = time.monotonic_ns() - self._fed_ns > self._stale_ns
            if self._paused or not stale:  # D-08: a loop that stopped feeding stops the beat
                self._serial.write(HEARTBEAT)

    def close(self) -> None:
        """A clean exit opens the D-08 relay (`HB,STOP`); SIGKILL never gets here."""
        self._stop.set()
        self._beater.join()  # no HB may follow the HB,STOP line
        self._serial.write(HEARTBEAT_STOP)
