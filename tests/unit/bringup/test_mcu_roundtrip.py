"""Host McuLink against the reference firmware's state machine through a fake serial line."""

import importlib.util
import queue
import threading
import time
from pathlib import Path

from kedalion.hardware.mcu import McuLink, arm

REPO = Path(__file__).resolve().parents[3]


def hbrelay():
    spec = importlib.util.spec_from_file_location("mcu_hbrelay", REPO / "hardware/mcu/hbrelay.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Wire:
    """Fake serial port: host writes go into hbrelay.Relay and its lines come back. readline()
    runs the firmware's timer check and returns b"" after 10 ms without a line, as pyserial
    does with a read timeout."""

    def __init__(self, timeout_ms):
        self.fw = hbrelay().Relay(timeout_ms)
        self.lock, self.lines = threading.Lock(), queue.Queue()
        self._emit(self.fw.start(True, False))

    def _emit(self, lines):
        for line in lines:
            self.lines.put(line.encode("ascii"))

    def write(self, data):
        with self.lock:
            self._emit(self.fw.receive(data.decode("ascii"), time.monotonic_ns() // 10**6))

    def contact(self, closed):
        with self.lock:
            self._emit(self.fw.inputs(closed, False, time.monotonic_ns() // 10**6))

    def readline(self):
        with self.lock:
            self._emit(self.fw.receive("", time.monotonic_ns() // 10**6))
        try:
            return self.lines.get(timeout=0.01)
        except queue.Empty:
            return b""


def until(condition, wait_s=5.0):
    deadline = time.monotonic() + wait_s
    while not condition():
        assert time.monotonic() < deadline, "condition not reached"
        time.sleep(0.005)


def test_the_beat_holds_the_relay_closed_until_the_clean_close():
    wire = Wire(timeout_ms=300)
    assert arm(wire) == ("ARMED", "ARM")
    link = McuLink("fake", 0.01, stale_s=60.0, serial=wire)
    assert link.request("?", 5.0) in {("ARMED", "ARM"), ("RUNNING", "HB")}
    assert link.monitor_closed is True
    until(lambda: link.relay == ("RUNNING", "HB"))
    time.sleep(0.6)  # twice the firmware timeout, one HB every 10 ms
    assert wire.fw.relay_on() and link.armed
    link.close()
    until(lambda: link.relay == ("LATCHED", "STOP"))
    assert not wire.fw.relay_on()


def test_a_loop_that_stops_feeding_the_link_drops_the_relay():
    wire = Wire(timeout_ms=300)
    arm(wire)
    link = McuLink("fake", 0.01, stale_s=0.05, serial=wire)  # nobody calls feed()
    until(lambda: link.relay == ("LATCHED", "TIMEOUT"))
    opened_ns = link.relay_log[-1][0]
    assert (opened_ns - link.last_beat_ns) / 10**6 >= 299  # the firmware timeout, ms floored
    assert not wire.fw.relay_on()
    link.close()


def test_the_contact_reaches_the_host_and_only_arm_closes_the_relay_again():
    wire = Wire(timeout_ms=10_000)
    arm(wire)
    link = McuLink("fake", 0.01, stale_s=60.0, serial=wire)
    until(lambda: link.relay == ("RUNNING", "HB"))
    wire.contact(False)
    until(lambda: link.monitor_closed is False and link.relay == ("LATCHED", "CONTACT"))
    assert link.request("ARM", 5.0) == ("LATCHED", "CONTACT")
    wire.contact(True)
    until(lambda: link.monitor_closed is True)
    assert link.request("?", 5.0) == ("LATCHED", "CONTACT")
    assert not wire.fw.relay_on()
    assert link.request("ARM", 5.0) == ("ARMED", "ARM")
    until(lambda: link.relay == ("RUNNING", "HB"))
    link.close()
