"""Board settings of the e-stop MCU firmware (MicroPython subset; hardware/mcu/README.md).

Board and pins: a Raspberry Pi Pico (RP2040) running MicroPython. Experience: a lab choice that
stays unverified until built; Week-0 rows 18 and 19 test it on the bench.
"""

CONTACT_PIN = 14  # GP14: S1 monitoring contact (contact 2, NC) to GND, internal pull-up
PEDAL_PIN = 15  # GP15: enabling pedal (momentary NO) to GND, internal pull-up
RELAY_PIN = 16  # GP16: input of the D-08 relay module (a transistor stage, never a bare coil)
HB_PIN = 17  # GP17: LED or probe; toggles on every HB line (the bench's last-HB edge)
CONTACT_CLOSED = 0  # pin level while the contact is closed (pulled to GND); open reads 1
PEDAL_HELD = 0  # pin level while the pedal is held
# An active-high relay module powered from this board only: a board in reset, booting or
# unpowered drives the pin low (the RP2040's reset pull-down, unverified until built) or not at
# all, so the relay stays open (Table 8a S1: de-energize to stop).
RELAY_ON = 1  # level that energizes the relay coil
RELAY_OFF = 1 - RELAY_ON
# Appendix Table 8a S1: a heartbeat relay timeout >= the PARK budget (5-10 s), never 250 ms. The
# budget is park.timeout_s = 10 s in configs/safety/limits.yaml (Table 8b); two periods of the
# Table 5 30 Hz loop (66.7 ms, rounded up) cover the last HB's period before a kill, from which
# Table 8e row 8 is timed; a test keeps it >= the budget plus two control periods.
HB_TIMEOUT_MS = 10067
POLL_MS = 1  # a loop pass waits at most this long for USB input (experience)
