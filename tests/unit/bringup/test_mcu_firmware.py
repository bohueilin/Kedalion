"""The D-08 relay state machine of the reference firmware (hardware/mcu/hbrelay.py) on CPython."""

import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
TIMEOUT_MS = 11000  # test value; the board's value is HB_TIMEOUT_MS in board_config.py


def load_hbrelay():
    spec = importlib.util.spec_from_file_location("mcu_hbrelay", REPO / "hardware/mcu/hbrelay.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hbrelay = load_hbrelay()


def armed():
    fw = hbrelay.Relay(TIMEOUT_MS)
    fw.start(True, False)
    assert fw.receive("ARM\n", 0) == ["M,1,EN,0\n", "R,ARMED,ARM,ARM\n"]
    return fw


def test_boot_is_latched_and_hb_alone_never_closes_the_relay():
    fw = hbrelay.Relay(TIMEOUT_MS)
    assert fw.start(True, False) == ["M,1,EN,0\n", "R,LATCHED,BOOT\n"]
    assert fw.receive("HB\nHB\n", 0) == []
    assert not fw.relay_on()
    assert fw.heartbeats == 2  # the HB pin still shows every line


def test_the_timeout_runs_from_the_first_hb_and_opens_the_relay():
    fw = armed()
    assert fw.receive("", 50_000) == []  # ARMED: the timer has not started
    assert fw.relay_on()
    assert fw.receive("HB\n", 50_000) == ["R,RUNNING,HB\n"]
    assert fw.receive("HB\n", 60_000) == []  # every HB restarts the timer
    assert fw.receive("", 60_000 + TIMEOUT_MS - 1) == []
    assert fw.relay_on()
    assert fw.receive("", 60_000 + TIMEOUT_MS) == ["R,LATCHED,TIMEOUT\n"]
    assert not fw.relay_on()


def test_a_late_hb_does_not_close_the_relay_again():
    fw = armed()
    fw.receive("HB\n", 0)
    assert fw.receive("HB\n", TIMEOUT_MS) == ["R,LATCHED,TIMEOUT\n"]  # timer checked first
    assert fw.receive("HB\nHB\n", TIMEOUT_MS + 1) == []
    assert not fw.relay_on()


def test_hb_stop_opens_the_relay():
    fw = armed()
    fw.receive("HB\n", 0)
    assert fw.receive("HB,STOP\n", 10) == ["R,LATCHED,STOP\n"]
    assert not fw.relay_on()
    assert fw.receive("HB,STOP\n", 11) == []  # already latched: nothing changes
    assert armed().receive("HB,STOP\n", 0) == ["R,LATCHED,STOP\n"]  # before the first HB too


def test_a_contact_opening_latches_and_a_reclose_needs_the_arm_line():
    fw = armed()
    fw.receive("HB\n", 0)
    assert fw.inputs(False, False, 5) == ["M,0,EN,0\n", "R,LATCHED,CONTACT\n"]
    assert fw.receive("ARM\n", 6) == ["M,0,EN,0\n", "R,LATCHED,CONTACT,ARM\n"]  # refused
    assert fw.inputs(True, False, 7) == ["M,1,EN,0\n"]  # the re-close is only reported
    assert fw.receive("HB\n?\n", 8) == ["M,1,EN,0\n", "R,LATCHED,CONTACT,?\n"]
    assert not fw.relay_on()
    assert fw.receive("ARM\n", 9) == ["M,1,EN,0\n", "R,ARMED,ARM,ARM\n"]
    assert fw.relay_on()


def test_arm_and_the_pedal_change_nothing_while_running():
    fw = armed()
    fw.receive("HB\n", 0)
    assert fw.receive("ARM\n", TIMEOUT_MS - 1) == ["M,1,EN,0\n", "R,RUNNING,HB,ARM\n"]
    assert fw.inputs(True, True, TIMEOUT_MS - 1) == ["M,1,EN,1\n"]
    assert fw.receive("", TIMEOUT_MS) == ["R,LATCHED,TIMEOUT\n"]  # ARM did not feed the timer


def test_crlf_split_lines_and_garbage():
    fw = armed()
    assert fw.receive("HB\r\n", 0) == ["R,RUNNING,HB\n"]
    assert fw.receive("XHB\nHB,STOPPED\n" + "A" * 50 + "\n", 1) == []
    assert fw.relay_on()
    assert fw.receive("HB,ST", 2) == []
    assert fw.receive("OP\n", 3) == ["R,LATCHED,STOP\n"]


def test_the_timer_survives_a_wrapping_tick_counter():
    period = 2**30  # MicroPython's ticks_ms period on 32-bit ports (test value)

    def ticks_diff(a, b):
        return (a - b + period // 2) % period - period // 2

    fw = hbrelay.Relay(TIMEOUT_MS, ticks_diff)
    fw.start(True, False)
    fw.receive("ARM\nHB\n", period - 5)
    assert fw.receive("", TIMEOUT_MS - 6) == []
    assert fw.receive("", TIMEOUT_MS - 5) == ["R,LATCHED,TIMEOUT\n"]
