"""Host McuLink against the reference firmware's state machine through a fake serial line."""

import importlib.util
import queue
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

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

    timeout = 0.01  # pyserial returns an empty read when this configured timeout expires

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


@pytest.mark.parametrize("prior", ["0", "1"])
@pytest.mark.parametrize(
    "bad", [b"M,?,EN,1\n", b"M,0,EN,?\n", b"M,0,OTHER,1\n", b"M,0,EN\n", b"M,0,EN,1"]
)
def test_invalid_monitor_report_cannot_confirm_contact_or_enable_pedal(prior, bad):
    wire = Wire(timeout_ms=10_000)
    link = McuLink("fake", 1.0, stale_s=60.0, serial=wire)
    try:
        wire.lines.put(f"M,{prior},EN,1\n".encode())
        until(lambda: link.pedal_held)
        wire.lines.put(bad)
        # The subsequent valid R report proves the reader has consumed the malformed M.
        wire.lines.put(b"R,RUNNING,HB\n")
        until(lambda: link.armed)
        assert link.monitor_closed is None
        assert not link.pedal_held
    finally:
        link.close()


@pytest.mark.parametrize(
    "bad",
    [
        b"R,LATCHED,typo\n",
        b"R,ARMED,HB\n",
        b"R,UNKNOWN,BOOT\n",
        b"R,LATCHED,CONTACT,junk\n",
        b"R,LATCHED\n",
        b"R,LATCHED,CONTACT",
    ],
)
def test_invalid_relay_report_revokes_cached_cut_without_fabricating_an_armed_state(bad):
    wire = Wire(timeout_ms=10_000)
    link = McuLink("fake", 1.0, stale_s=60.0, serial=wire)
    try:
        until(lambda: link.relay == ("LATCHED", "BOOT"))
        wire.lines.put(bad)
        wire.lines.put(b"M,1,EN,1\n")
        until(lambda: link.pedal_held)
        assert link.relay is None and not link.armed
        assert [row[1:] for row in link.relay_log] == [("LATCHED", "BOOT")]
    finally:
        link.close()


@pytest.mark.parametrize("only_reply", [b"R,ARMED,TYPO,ARM\n", b"R,ARMED,ARM,ARM", b""])
def test_bad_or_missing_arm_reply_finishes_without_waiting_for_a_second_reply(only_reply):
    class SingleReply:
        timeout = 0.01

        def write(self, data):
            assert data == b"ARM\n"

        def readline(self):
            assert not hasattr(self, "answered"), "the firmware answers ARM only once"
            self.answered = True
            return only_reply

    assert arm(SingleReply()) is None


@pytest.mark.parametrize("final_read", [b"", ConnectionError("fake read failed")])
def test_late_unsolicited_line_leaves_only_remaining_arm_timeout(monkeypatch, final_read):
    from kedalion.hardware import mcu

    class LateReply:
        timeout = 10.0
        now = 100.0

        def write(self, data):
            assert data == b"ARM\n"

        def readline(self):
            if self.now == 100.0:
                self.now += 9.75
                return b"M,1,EN,0\n"
            assert self.timeout == 0.25
            self.now += self.timeout
            if isinstance(final_read, Exception):
                raise final_read
            return final_read

    wire = LateReply()
    monkeypatch.setattr(mcu, "time", SimpleNamespace(monotonic=lambda: wire.now))
    if isinstance(final_read, Exception):
        with pytest.raises(ConnectionError, match="fake read failed"):
            arm(wire)
    else:
        assert arm(wire) is None
    assert wire.now == 110.0 and wire.timeout == 10.0


def test_arm_waits_for_tagged_reply_after_valid_unsolicited_relay_report():
    class RefusedArm:
        timeout = 1.0
        lines = iter([b"R,ARMED,ARM\n", b"M,0,EN,0\n", b"R,LATCHED,CONTACT,ARM\n"])

        def write(self, data):
            assert data == b"ARM\n"

        def readline(self):
            return next(self.lines)

    assert arm(RefusedArm()) == ("LATCHED", "CONTACT")


@pytest.mark.parametrize(
    ("events", "contact", "relay", "accepted"),
    [
        ([b"M,0,EN,0\n", b"R,LATCHED,CONTACT\n"], False, ("LATCHED", "CONTACT"), False),
        ([b"M,0,EN,0\n"], False, ("ARMED", "ARM"), False),
        ([b"M,?,EN,0\n"], None, ("ARMED", "ARM"), False),
        ([b"R,LATCHED,TIMEOUT\n"], True, ("LATCHED", "TIMEOUT"), False),
        ([b"R,RUNNING,HB\n"], True, ("RUNNING", "HB"), True),
    ],
)
def test_heartbeat_checks_current_inputs_after_tagged_reply(
    monkeypatch, events, contact, relay, accepted
):
    # Exercise the real MCU reader with a deterministic handoff to the startup caller.
    # Serial discovery is stubbed, and the control heartbeat period cannot fire during the test.
    ports = SimpleNamespace(comports=lambda: [])
    monkeypatch.setitem(sys.modules, "serial.tools", SimpleNamespace(list_ports=ports))
    source = REPO / "src/kedalion/lerobot_adapters/guarded_session.py"
    spec = importlib.util.spec_from_file_location("guarded_session_heartbeat_test", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "load_port_identities", lambda *a, **kw: {})
    monkeypatch.setattr(module, "bind_ports", lambda *a: {"estop_mcu": "fake"})
    wire = Wire(timeout_ms=10_000)
    assert arm(wire) == ("ARMED", "ARM")

    class InterleavedLink(McuLink):
        def request(self, token, wait_s):
            reply = super().request(token, wait_s)
            assert reply == ("ARMED", "ARM")
            for event in events:
                wire.lines.put(event)
            until(lambda: self.monitor_closed is contact and self.relay == relay)
            return reply

    link = InterleavedLink("fake", 60.0, stale_s=60.0, serial=wire)
    monkeypatch.setattr(module, "McuLink", lambda *a, **kw: link)
    try:
        if accepted:
            assert module.heartbeat(REPO) is link
        else:
            with pytest.raises(RuntimeError, match="e-stop MCU"):
                module.heartbeat(REPO)
            assert not wire.fw.relay_on()  # refusal sent HB,STOP
    finally:
        link.close()


def test_reader_transport_loss_invalidates_last_known_contact_and_relay():
    class LostWire(Wire):
        def readline(self):
            data = super().readline()
            if data == b"disconnect":
                raise OSError("fake serial transport lost")
            return data

    wire = LostWire(timeout_ms=10_000)
    link = McuLink("fake", 1.0, stale_s=60.0, serial=wire)
    try:
        wire.lines.put(b"M,0,EN,1\n")
        until(lambda: link.monitor_closed is False and link.relay == ("LATCHED", "BOOT"))
        wire.lines.put(b"disconnect")
        until(lambda: link.monitor_closed is None and link.relay is None, wait_s=0.5)
        assert not link.pedal_held and not link.armed
    finally:
        link.close()


@pytest.mark.parametrize("bad", [b"X,0,EN,1\n", b"\xff,BOGUS\n", b"\n"])
def test_unknown_protocol_line_revokes_both_sources_of_cut_evidence(bad):
    wire = Wire(timeout_ms=10_000)
    link = McuLink("fake", 1.0, stale_s=60.0, serial=wire)
    try:
        wire.lines.put(b"M,0,EN,1\n")
        until(lambda: link.monitor_closed is False and link.relay == ("LATCHED", "BOOT"))
        wire.lines.put(bad)
        until(lambda: link.monitor_closed is None and link.relay is None, wait_s=0.5)
        assert not link.pedal_held
        wire.lines.put(b"M,1,EN,1\n")
        until(lambda: link.monitor_closed is True and link.pedal_held)
        assert link.relay is None
    finally:
        link.close()


def test_blocking_serial_eof_revokes_previous_cut_but_timed_empty_read_is_idle():
    wire = Wire(timeout_ms=10_000)
    link = McuLink("fake", 1.0, stale_s=60.0, serial=wire)
    try:
        wire.lines.put(b"M,0,EN,1\n")
        until(lambda: link.monitor_closed is False and link.relay == ("LATCHED", "BOOT"))
        # Two empty reads at a finite timeout must not invent a monitoring transition.
        wire.lines.put(b"")
        wire.lines.put(b"")
        wire.lines.put(b"M,0,EN,0\n")
        until(lambda: not link.pedal_held)
        assert link.monitor_closed is False and link.relay == ("LATCHED", "BOOT")
        wire.timeout = None
        wire.lines.put(b"")
        until(lambda: link.monitor_closed is None and link.relay is None, wait_s=0.5)
    finally:
        link.close()


@pytest.mark.parametrize("stop_failure", [False, True])
def test_heartbeat_setup_write_failure_releases_owned_serial_and_joins_workers(
    monkeypatch, stop_failure
):
    class BrokenWire:
        def __init__(self):
            self.wake = threading.Event()
            self.closed = False
            self.writes = []

        def readline(self):
            assert self.wake.wait(5)
            return b""

        def write(self, data):
            self.writes.append(data)
            if data == b"?\n" or stop_failure:
                raise OSError(f"write failed: {data!r}")

        def cancel_read(self):
            self.wake.set()

        def close(self):
            self.closed = True

    wire = BrokenWire()
    monkeypatch.setitem(
        sys.modules, "serial", SimpleNamespace(Serial=lambda _, *, write_timeout: wire)
    )
    monkeypatch.setitem(
        sys.modules,
        "serial.tools",
        SimpleNamespace(list_ports=SimpleNamespace(comports=lambda: [])),
    )
    spec = importlib.util.spec_from_file_location(
        "failed_startup", REPO / "src/kedalion/lerobot_adapters/guarded_session.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "load_port_identities", lambda *a, **kw: {})
    monkeypatch.setattr(module, "bind_ports", lambda *a: {"estop_mcu": "fake"})
    link = McuLink("fixture", 60.0, stale_s=60.0)
    monkeypatch.setattr(module, "McuLink", lambda *a, **kw: link)
    try:
        with pytest.raises(OSError, match=r"write failed: b'\?") as exc:
            module.heartbeat(REPO)
        assert wire.closed and wire.writes == [b"?\n", b"HB,STOP\n"]
        assert not link._reader.is_alive() and not link._beater.is_alive()
        if stop_failure:
            assert "HB,STOP" in str(exc.value.__notes__)
        link.close()  # repeat cleanup after an exception
        assert len(wire.writes) == 2
    finally:
        wire.wake.set()


def test_blocked_heartbeat_and_stop_use_finite_owned_write_timeout(monkeypatch):
    class JammedPort:
        def __init__(self, port, *, write_timeout=None):
            self.write_timeout = write_timeout
            self.blocked = threading.Event()
            self.cancelled = threading.Event()
            self.closed = False
            self.writes = []

        def write(self, data):
            self.writes.append(data)
            self.blocked.set()
            # Model pySerial's finite write timeout. The fallback keeps the red test bounded.
            assert self.write_timeout == 0.05, "unbounded serial write"
            threading.Event().wait(self.write_timeout)
            raise TimeoutError(f"write timeout {data!r}")

        def readline(self):
            assert self.cancelled.wait(2)
            return b""

        def cancel_read(self):
            self.cancelled.set()

        def close(self):
            self.closed = True
            raise OSError("secondary close failure")

    monkeypatch.setitem(sys.modules, "serial", SimpleNamespace(Serial=JammedPort))
    link = McuLink("fixture", period_s=0.001, stale_s=0.05)
    wire = link._serial
    assert wire.blocked.wait(2)
    with pytest.raises(TimeoutError, match=r"write timeout b'HB\\n'") as exc:
        link.close()
    assert wire.writes == [b"HB\n", b"HB,STOP\n"] and wire.closed
    assert "HB,STOP" in str(exc.value.__notes__)
    assert "secondary close failure" in str(exc.value.__notes__)
    assert not link._reader.is_alive() and not link._beater.is_alive()


def test_stalled_reader_join_reports_timeout_and_still_closes_serial():
    from unittest.mock import Mock

    link = McuLink.__new__(McuLink)
    link._closed = threading.Event()
    link._owns_serial = True
    link._stale_ns = 50_000_000
    link.stop_heartbeat = Mock()
    link._serial, link._reader = Mock(), Mock()
    link._reader.is_alive.return_value = True
    with pytest.raises(TimeoutError, match="MCU reader"):
        link.close()
    link._reader.join.assert_called_once_with(2.05)
    link._serial.close.assert_called_once()


def test_stalled_heartbeat_skips_stop_and_releases_owned_port():
    from unittest.mock import Mock

    link = McuLink.__new__(McuLink)
    link._stop, link._closed = threading.Event(), threading.Event()
    link._owns_serial, link._beat_error = True, None
    link._stale_ns = 50_000_000
    link._serial, link._reader, link._beater, link._send = Mock(), Mock(), Mock(), Mock()
    link._reader.is_alive.return_value = False
    link._beater.is_alive.return_value = True
    link._serial.close.side_effect = OSError("port release failed")
    with pytest.raises(TimeoutError, match="heartbeat") as exc:
        link.close()
    link._beater.join.assert_called_once_with(2.05)
    link._send.assert_not_called()
    link._serial.close.assert_called_once()
    assert "port release failed" in str(exc.value.__notes__)
