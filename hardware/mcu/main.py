"""RP2040 board shim of the e-stop MCU (MicroPython; experience, unverified until built).

Runs hbrelay.Relay on the pins of board_config. Every pass reads the monitoring contact and the
pedal, waits at most POLL_MS for one character of USB serial input, lets the state machine check
its timer and handle the input, prints its lines and drives the D-08 relay and the HB pin. Any
exception, and the Ctrl-C that mpremote sends before it copies files, opens the relay before
the board returns to the REPL. MicroPython runs this file at boot.
"""

import select
import sys
import time

import board_config as cfg
from hbrelay import Relay
from machine import Pin


def run():
    relay = Pin(cfg.RELAY_PIN, Pin.OUT, value=cfg.RELAY_OFF)
    hb = Pin(cfg.HB_PIN, Pin.OUT, value=0)
    contact = Pin(cfg.CONTACT_PIN, Pin.IN, Pin.PULL_UP)
    pedal = Pin(cfg.PEDAL_PIN, Pin.IN, Pin.PULL_UP)
    poller = select.poll()
    poller.register(sys.stdin, select.POLLIN)
    fw = Relay(cfg.HB_TIMEOUT_MS, time.ticks_diff)
    out = fw.start(contact.value() == cfg.CONTACT_CLOSED, pedal.value() == cfg.PEDAL_HELD)
    try:
        while True:
            if fw.relay_on():
                relay.value(cfg.RELAY_ON)
            else:
                relay.value(cfg.RELAY_OFF)
            hb.value(fw.heartbeats & 1)
            for line in out:
                sys.stdout.write(line)
            closed = contact.value() == cfg.CONTACT_CLOSED
            held = pedal.value() == cfg.PEDAL_HELD
            chunk = ""
            if poller.poll(cfg.POLL_MS):
                chunk = sys.stdin.read(1)
            now = time.ticks_ms()
            out = fw.inputs(closed, held, now) + fw.receive(chunk, now)
    finally:
        relay.value(cfg.RELAY_OFF)


run()
