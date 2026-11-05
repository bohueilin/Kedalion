# E-stop MCU reference firmware (S1 monitoring contact, D-08 heartbeat relay)

Unverified until built: the board, the pins, the relay module and every MicroPython behaviour
named here are a lab choice (experience) until Week-0 rows 18 and 19 pass on the bench
(`docs/protocols/week0-gate.md`).

The MCU reads the S1 mushroom's monitoring contact (contact 2) and the enabling pedal, reports
both to the host and drives the D-08 heartbeat relay (appendix Table 8a S1; design D-08). The
relay is the D-08 backstop only. The mushroom switch and the self-holding relay of S1 stay
hardware and never depend on this firmware: the heartbeat relay's contact sits in series in the
self-holding relay's coil circuit, so the firmware can drop that relay but never latch it. Only
the ARM button latches it.

| File | Runs on | Role |
|---|---|---|
| `hbrelay.py` | board and CPython | line protocol and timer state machine, unit-tested in CI |
| `board_config.py` | board and CPython | pins, pin levels, heartbeat timeout, loop pass |
| `main.py` | board only | RP2040 shim: polls USB serial and the inputs, drives the relay |

The line protocol is in `docs/protocols/week0-gate.md` ("E-stop monitoring MCU line protocol").
In short: the relay opens and latches at boot, on a timeout (no `HB` for `HB_TIMEOUT_MS` once
the first `HB` arrived), on `HB,STOP` and on a contact opening; only the host's `ARM` line,
accepted while the contact is closed, closes it again.

## Board and wiring (experience, unverified until built)

A Raspberry Pi Pico (RP2040) running MicroPython, powered from the host's USB port. Pins are in
`board_config.py`:

- `CONTACT_PIN`: the monitoring contact (positive-opening NC) between the pin and GND, with the
  internal pull-up, so a broken wire reads open and latches the relay.
- `PEDAL_PIN`: the enabling pedal (momentary NO) between the pin and GND, internal pull-up.
- `RELAY_PIN`: the input of a relay module with its own transistor stage and flyback diode,
  never a bare coil. The relay contact sits in series in the S1 self-holding relay's coil
  circuit and is rated for that coil's current (BOM). Use an active-high module powered from the
  board (`RELAY_ON` = 1); an active-low module, or one with its own supply, can close the relay
  while the RP2040 is in reset, booting or unpowered.
- `HB_PIN`: an LED with its resistor, or a probe; it toggles on every `HB` line, which gives
  the bench its "last HB" edge.

## MicroPython subset

`hbrelay.py` and `board_config.py` run unchanged under CPython 3.12 (CI) and MicroPython (the
board). `tests/unit/bringup/test_mcu_board.py` checks the parts an AST can check:

- `hbrelay.py` and `board_config.py` import nothing. `main.py` imports only MicroPython's
  `machine` (`Pin`), `select` (`poll` on `sys.stdin`), `sys` and `time` (`ticks_ms`,
  `ticks_diff`), and the two files beside it.
- No f-strings (MicroPython's f-strings lack some CPython features), no `%` and no
  `str.format`: strings are joined with `+`.
- No annotations, no decorators, no `match`, no `async`, no `:=`, no `except*`, no
  `from __future__`.
- Only `str`, `list`, `int` and `bool` operations: `+`, comparisons, `len`, `str.strip`,
  `list.append`, iteration over a string, `&` on an int.
- Times are integer milliseconds from the caller. On the board `diff` is `time.ticks_diff`,
  because the tick counter wraps; in CI it is plain subtraction.

## Flashing and the bench test

Week-0 rows 18 and 19 in `docs/protocols/week0-gate.md`: copy the three files with `mpremote`,
then `uv run python -m kedalion.hardware.mcu bench` with the relay module on the bench, outside
the S1 circuit and with no servo power.
